"""
Suite de pruebas unitarias y de integración para SCRUM-137:
Validación de saldo y denominaciones en TurnoCaja y asentamiento atómico desde Kiosco y Transactions.

Verifica:
1. Pre-validación en ``TransactionService.check_cash_shift_availability`` de saldo monetario
   y disponibilidad exacta de denominaciones en ``BanknoteInventory`` / ``denominations_breakdown_json``.
2. Bloqueo preventivo y rollback atómico cuando el turno está cerrado, tiene saldo insuficiente
   o carece de las denominaciones físicas necesarias para armar el cambio/entrega.
3. Generación atómica de ``MovimientoCaja`` (``CashMovement``) de INGRESO (moneda entregada
   por el cliente) y EGRESO (moneda dispensada) y sincronización con ``BanknoteInventory``.
4. Conexión integral entre ``/kiosk/``, ``/kiosk/api/transact/`` y el módulo de Caja (``/cash/``),
   verificando operaciones multidivisa y visibilidad inmediata en el estado del turno.
"""

from decimal import Decimal
import json
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from apps.cash.inventory_models import (
    BanknoteInventory,
    BanknoteMovement,
    CurrencyDenomination,
    LocationType,
    ShiftDenominationCount,
)
from apps.cash.models import (
    CashMovement,
    CashRegister,
    CashRegisterStatus,
    CashShift,
    MovementFlow,
    MovementType,
    ShiftStatus,
)
from apps.cash.services import CashService, CashShiftError, InsufficientCashBalanceError
from customers.models import Cliente
from payments.models import EntidadFinanciera, PaymentMethod, ReceivingMethod
from rates.models import Currency, ExchangeRate, SegmentCommission
from transactions.models import ElectronicInvoice, FacturaSeguraConfig, Transaction
from transactions.services import TransactionService

User = get_user_model()


class CashShiftAvailabilityAndKioskIntegrationTests(TestCase):
    """Pruebas unitarias e integración para validación Caja-Transacción y conexión Kiosco-Caja (SCRUM-137)."""

    def setUp(self):
        cfg = FacturaSeguraConfig.get_config()
        cfg.total_quota = 500
        cfg.used_quota = 0
        cfg.test_quota_reserved = 10
        cfg.test_quota_used = 0
        cfg.save()

        self.group_cajero, _ = Group.objects.get_or_create(name='cajero')

        self.cajero = User.objects.create_user(
            username='cajero_kiosco',
            email='cajero.kiosk@globalexchange.com.py',
            password='Password123!',
        )
        self.cajero.groups.add(self.group_cajero)

        self.cliente = Cliente.objects.create(
            nombre='María Kiosco S.A.',
            documento_ruc='80055443-2',
            correo='maria@kiosco.com.py',
            segmentacion=Cliente.Segmentacion.MINORISTA,
            is_active=True,
        )

        self.pyg = Currency.objects.create(code='PYG', name='Guaraní', symbol='Gs', decimals=0, is_active=True)
        self.usd = Currency.objects.create(code='USD', name='Dólar', symbol='$', decimals=2, is_active=True)
        self.eur = Currency.objects.create(code='EUR', name='Euro', symbol='€', decimals=2, is_active=True)

        now = timezone.now()
        self.rate_usd = ExchangeRate.objects.create(
            base_currency=self.usd,
            target_currency=self.pyg,
            buy_rate=Decimal('7800.00'),
            sell_rate=Decimal('7900.00'),
            valid_from=now - timezone.timedelta(days=1),
            is_active=True,
        )
        self.rate_eur = ExchangeRate.objects.create(
            base_currency=self.eur,
            target_currency=self.pyg,
            buy_rate=Decimal('8400.00'),
            sell_rate=Decimal('8600.00'),
            valid_from=now - timezone.timedelta(days=1),
            is_active=True,
        )

        SegmentCommission.objects.create(
            segment=Cliente.Segmentacion.MINORISTA,
            commission_percentage=Decimal('1.00'),
            fixed_fee=Decimal('0.00'),
            spread_discount_percentage=Decimal('0.00'),
            is_active=True,
        )

        self.register = CashRegister.objects.create(
            register_code='CAJA-KIOSK-01',
            name='Caja Mostrador / Kiosco 1',
            branch_name='Casa Central',
            status=CashRegisterStatus.CLOSED,
            is_active=True,
        )

        # Denominaciones oficiales
        self.denom_usd_100 = CurrencyDenomination.objects.create(currency=self.usd, value=Decimal('100.00'), order=1)
        self.denom_usd_50 = CurrencyDenomination.objects.create(currency=self.usd, value=Decimal('50.00'), order=2)
        self.denom_usd_20 = CurrencyDenomination.objects.create(currency=self.usd, value=Decimal('20.00'), order=3)
        self.denom_pyg_100k = CurrencyDenomination.objects.create(currency=self.pyg, value=Decimal('100000.00'), order=1)
        self.denom_pyg_50k = CurrencyDenomination.objects.create(currency=self.pyg, value=Decimal('50000.00'), order=2)

    def _open_shift_with_inventory(self, usd_100=5, usd_50=0, usd_20=0, pyg_100k=50, pyg_50k=20) -> CashShift:
        usd_total = Decimal(usd_100 * 100 + usd_50 * 50 + usd_20 * 20)
        pyg_total = Decimal(pyg_100k * 100000 + pyg_50k * 50000)
        shift = CashService.open_shift(
            cash_register=self.register,
            cashier=self.cajero,
            initial_balances={
                'USD': usd_total,
                'PYG': pyg_total,
                'EUR': Decimal('1000.00'),
            },
            opening_notes='Apertura con inventario controlado SCRUM-137',
        )
        inv_items = [
            (self.usd, self.denom_usd_100, usd_100),
            (self.usd, self.denom_usd_50, usd_50),
            (self.usd, self.denom_usd_20, usd_20),
            (self.pyg, self.denom_pyg_100k, pyg_100k),
            (self.pyg, self.denom_pyg_50k, pyg_50k),
        ]
        for curr, denom, qty in inv_items:
            BanknoteInventory.objects.update_or_create(
                location_type=LocationType.REGISTER,
                cash_register=self.register,
                currency=curr,
                denomination=denom,
                defaults={'quantity': qty},
            )
            ShiftDenominationCount.objects.update_or_create(
                shift=shift,
                currency=curr,
                denomination=denom,
                defaults={'opening_quantity': qty, 'system_expected_quantity': qty},
            )
        return shift

    def test_check_cash_shift_availability_validates_balance_and_denominations(self):
        """
        Verifica que check_cash_shift_availability valide tanto el saldo total
        como la combinabilidad física de billetes disponibles en la caja.
        """
        # 5 billetes de $100 = $500 totales, sin billetes de $50 ni $20
        shift = self._open_shift_with_inventory(usd_100=5, usd_50=0, usd_20=0)

        # $200 USD: saldo OK y combinable con 2x$100
        res = TransactionService.check_cash_shift_availability(
            shift=shift,
            currency_out=self.usd,
            amount_out=Decimal('200.00'),
        )
        self.assertTrue(res['available'])
        self.assertEqual(res['available_balance'], Decimal('500.0000'))
        self.assertEqual(res['resulting_balance'], Decimal('300.0000'))
        self.assertEqual(res['denominations_out_by_value'], {'100': 2})

        # $50 USD: aunque saldo total es $500, solo hay billetes de $100 -> debe fallar
        with self.assertRaises(InsufficientCashBalanceError) as ctx_denom:
            TransactionService.check_cash_shift_availability(
                shift=shift,
                currency_out=self.usd,
                amount_out=Decimal('50.00'),
            )
        self.assertIn('Denominaciones físicas insuficientes', str(ctx_denom.exception))

        # $600 USD: saldo total insuficiente -> debe fallar
        with self.assertRaises(InsufficientCashBalanceError) as ctx_bal:
            TransactionService.check_cash_shift_availability(
                shift=shift,
                currency_out=self.usd,
                amount_out=Decimal('600.00'),
            )
        self.assertIn('Saldo insuficiente', str(ctx_bal.exception))

    def test_check_cash_shift_availability_with_shift_json_breakdown(self):
        """Verifica validación de denominaciones usando denominations_breakdown_json cuando no hay BanknoteInventory."""
        shift = CashService.open_shift(
            cash_register=self.register,
            cashier=self.cajero,
            initial_balances={'USD': Decimal('300.00')},
            denominations_breakdown={'USD': {'100': 3}},
        )

        # 150 USD no combinable con solo 3x100
        with self.assertRaises(InsufficientCashBalanceError):
            TransactionService.check_cash_shift_availability(
                shift=shift,
                currency_out=self.usd,
                amount_out=Decimal('150.00'),
            )

        # 200 USD combinable con 2x100
        res = TransactionService.check_cash_shift_availability(
            shift=shift,
            currency_out=self.usd,
            amount_out=Decimal('200.00'),
        )
        self.assertEqual(res['denominations_out_by_value'], {'100': 2})

    def test_process_cash_payment_syncs_banknote_inventory_and_shift_counts(self):
        """
        Verifica que process_cash_payment valide denominaciones, genere MovimientoCaja IN/OUT
        y actualice BanknoteInventory + BanknoteMovement + ShiftDenominationCount atómicamente.
        """
        shift = self._open_shift_with_inventory(usd_100=3, usd_50=2, usd_20=2, pyg_100k=20, pyg_50k=10)
        entidad = EntidadFinanciera.objects.create(nombre='Caja Sucursal', tipo='BANCO', activo=True)
        mp = PaymentMethod.objects.create(
            cliente=self.cliente, tipo_medio='EFECTIVO', entidad_bancaria=entidad,
            numero_cuenta='CAJA', titular=self.cliente.nombre, activo=True,
        )
        mr = ReceivingMethod.objects.create(
            cliente=self.cliente, entidad_bancaria=entidad, tipo_cuenta='AHORRO',
            numero_cuenta='CAJA', titular=self.cliente.nombre, activo=True,
        )

        # Cliente entrega 1.350.000 PYG (13x100k + 1x50k) y recibe 170 USD (1x100 + 1x50 + 1x20)
        tx = Transaction.objects.create(
            cliente=self.cliente,
            tipo_operacion=Transaction.TipoOperacion.COMPRA,
            base_currency=self.usd,
            target_currency=self.pyg,
            exchange_rate=self.rate_usd,
            tasa_base=Decimal('7900.00'),
            comision_segmento=Decimal('0.00'),
            tasa_neta=Decimal('7900.00'),
            monto_origen=Decimal('1350000.00'),
            monto_destino=Decimal('170.00'),
            medio_pago_origen=mp,
            medio_acreditacion_destino=mr,
            estado=Transaction.Estado.PENDIENTE,
        )

        completed = TransactionService.process_cash_payment(
            transaction_obj=tx,
            shift=shift,
            cashier=self.cajero,
            denominations_in={'100000': 13, '50000': 1},
            currency_in=self.pyg,
            currency_out=self.usd,
            is_test=True,
        )
        self.assertEqual(completed.estado, Transaction.Estado.COMPLETADA)

        # Movimiento IN en PYG y OUT en USD
        mov_in = CashMovement.objects.get(transaction=completed, flow=MovementFlow.IN)
        mov_out = CashMovement.objects.get(transaction=completed, flow=MovementFlow.OUT)
        self.assertEqual(mov_in.currency, self.pyg)
        self.assertEqual(mov_in.amount, Decimal('1350000.0000'))
        self.assertEqual(mov_out.currency, self.usd)
        self.assertEqual(mov_out.amount, Decimal('170.0000'))
        self.assertEqual(mov_out.denominations_json, {'100': 1, '50': 1, '20': 1})

        # Inventario físico actualizado en caja
        self.assertEqual(
            BanknoteInventory.objects.get(cash_register=self.register, denomination=self.denom_usd_100).quantity, 2
        )
        self.assertEqual(
            BanknoteInventory.objects.get(cash_register=self.register, denomination=self.denom_usd_50).quantity, 1
        )
        self.assertEqual(
            BanknoteInventory.objects.get(cash_register=self.register, denomination=self.denom_usd_20).quantity, 1
        )
        self.assertEqual(
            BanknoteInventory.objects.get(cash_register=self.register, denomination=self.denom_pyg_100k).quantity, 33
        )
        self.assertEqual(BanknoteMovement.objects.filter(transaction=completed).count(), 5)

    def test_kiosk_transact_blocked_when_registers_exist_and_no_shift_open(self):
        """
        Si existen cajas registradoras configuradas pero ningún turno abierto,
        /kiosk/api/transact/ debe bloquear la operación preventivamente con HTTP 400.
        """
        client = Client()
        resp = client.post(reverse('kiosk:api_transact'), {
            'source_currency': 'PYG',
            'target_currency': 'USD',
            'amount': '797900',
            'amount_mode': 'source',
            'customer_id': self.cliente.id,
            'is_test': 'true',
        })
        self.assertEqual(resp.status_code, 400)
        data = resp.json()
        self.assertFalse(data['success'])
        self.assertIn('turno de caja abierto', data['error'])
        self.assertEqual(Transaction.objects.count(), 0)
        self.assertEqual(CashMovement.objects.count(), 0)

    def test_kiosk_transact_pyg_to_usd_creates_cash_movements_and_updates_shift_view(self):
        """
        Al operar PYG -> USD desde /kiosk/api/transact/ con un TurnoCaja abierto:
        - Se asienta IN en PYG (797.900) y OUT en USD (100.00) en TurnoCaja.
        - Se descuentan billetes de BanknoteInventory.
        - La operación aparece en el dashboard (/cash/) y en detalle de turno (/cash/shifts/<id>/).
        """
        shift = self._open_shift_with_inventory(usd_100=5, usd_50=2, usd_20=5)
        init_pyg = shift.calculate_current_balance('PYG')
        init_usd = shift.calculate_current_balance('USD')

        client = Client()
        client.force_login(self.cajero)

        # La vista /kiosk/ expone el turno conectado
        home_resp = client.get(reverse('kiosk:home'))
        self.assertEqual(home_resp.status_code, 200)
        self.assertContains(home_resp, self.register.register_code)
        self.assertContains(home_resp, shift.shift_number)

        resp = client.post(reverse('kiosk:api_transact'), {
            'source_currency': 'PYG',
            'target_currency': 'USD',
            'amount': '797900',
            'amount_mode': 'source',
            'customer_id': self.cliente.id,
            'shift_id': shift.id,
            'bills': json.dumps({'100000': 7, '50000': 1}),
            'is_test': 'true',
        })
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data['success'])
        self.assertEqual(data['cash_shift_number'], shift.shift_number)
        self.assertEqual(data['cash_register_code'], self.register.register_code)
        self.assertEqual(data['cash_movements_count'], 2)

        tx = Transaction.objects.get(id=data['transaction_id'])
        self.assertEqual(tx.estado, Transaction.Estado.COMPLETADA)
        self.assertEqual(tx.pasarela_pago, 'KIOSK_EFECTIVO')

        # Verificar saldos en TurnoCaja
        self.assertEqual(shift.calculate_current_balance('PYG'), init_pyg + Decimal('797900.00'))
        self.assertEqual(shift.calculate_current_balance('USD'), init_usd - Decimal('100.00'))

        # Verificar movimientos IN y OUT exactos
        mov_in = CashMovement.objects.get(transaction=tx, flow=MovementFlow.IN)
        mov_out = CashMovement.objects.get(transaction=tx, flow=MovementFlow.OUT)
        self.assertEqual(mov_in.currency, self.pyg)
        self.assertEqual(mov_in.amount, Decimal('797900.0000'))
        self.assertEqual(mov_out.currency, self.usd)
        self.assertEqual(mov_out.amount, Decimal('100.0000'))

        # Verificar visibilidad inmediata en /cash/ (estado de caja) y /cash/shifts/<pk>/
        dash_resp = client.get(reverse('cash:dashboard'))
        self.assertEqual(dash_resp.status_code, 200)
        self.assertContains(dash_resp, tx.codigo_referencia)
        self.assertContains(dash_resp, '[Kiosco]')

        detail_resp = client.get(reverse('cash:shift_detail', kwargs={'pk': shift.pk}))
        self.assertEqual(detail_resp.status_code, 200)
        self.assertContains(detail_resp, tx.codigo_referencia)

    def test_kiosk_transact_rollback_on_insufficient_cash_or_denomination_in_shift(self):
        """
        Si el TurnoCaja no posee saldo o denominaciones suficientes para dispensar desde Kiosco,
        la operación se rechaza con HTTP 400 y rollback total (sin tx, movimientos ni factura).
        """
        # Solo 1 billete de $100 USD ($100 totales), sin $50
        shift = self._open_shift_with_inventory(usd_100=1, usd_50=0, usd_20=0)

        client = Client()
        # Pedir 200 USD (excede los $100 disponibles en TurnoCaja)
        resp_bal = client.post(reverse('kiosk:api_transact'), {
            'source_currency': 'PYG',
            'target_currency': 'USD',
            'amount': '200',
            'amount_mode': 'target',
            'customer_id': self.cliente.id,
            'shift_id': shift.id,
            'is_test': 'true',
        })
        self.assertEqual(resp_bal.status_code, 400)
        self.assertIn('Saldo insuficiente', resp_bal.json()['error'])

        # Pedir 50 USD (saldo $100 alcanza, pero solo hay 1 billete de $100)
        resp_den = client.post(reverse('kiosk:api_transact'), {
            'source_currency': 'PYG',
            'target_currency': 'USD',
            'amount': '50',
            'amount_mode': 'target',
            'customer_id': self.cliente.id,
            'shift_id': shift.id,
            'is_test': 'true',
        })
        self.assertEqual(resp_den.status_code, 400)
        self.assertIn('Denominaciones físicas insuficientes', resp_den.json()['error'])

        # Garantizar rollback íntegro
        self.assertEqual(Transaction.objects.count(), 0)
        self.assertEqual(ElectronicInvoice.objects.count(), 0)
        self.assertFalse(CashMovement.objects.exclude(movement_type=MovementType.INITIAL_FLOAT).exists())
