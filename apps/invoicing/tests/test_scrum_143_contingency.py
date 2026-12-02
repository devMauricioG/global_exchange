"""
Pruebas Unitarias y de Integración para SCRUM-143:
Protocolo de contingencia fiscal y cola persistente de reintentos SIFEN.
"""

from decimal import Decimal
import json
from unittest.mock import MagicMock, patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.cash.models import CashMovement, CashRegister, CashRegisterStatus
from apps.cash.services import CashService
from apps.invoicing.exceptions import InvoiceProviderError
from apps.invoicing.models import FacturaElectronica, InvoiceRetryQueue
from apps.invoicing.providers import FacturaSeguraProvider, MockInvoiceProvider, reset_invoice_provider
from apps.invoicing.services import InvoiceContingencyService
from customers.models import Cliente
from payments.models import EntidadFinanciera, PaymentMethod, ReceivingMethod
from rates.models import Currency, ExchangeRate, SegmentCommission
from transactions.models import ElectronicInvoice, FacturaSeguraConfig, Transaction
from transactions.services import TransactionService

User = get_user_model()


class Scrum143ContingencyProtocolTests(TestCase):
    """Suite de pruebas para el flujo de contingencia fiscal y encolado SIFEN (SCRUM-143)."""

    def setUp(self):
        self.client = Client()
        cfg = FacturaSeguraConfig.get_config()
        cfg.total_quota = 500
        cfg.used_quota = 0
        cfg.test_quota_reserved = 10
        cfg.test_quota_used = 0
        cfg.save()

        cajero_group, _ = Group.objects.get_or_create(name='cajero')
        user_group, _ = Group.objects.get_or_create(name='user')

        self.cashier = User.objects.create_user(
            username='cajero_143',
            email='cajero143@test.com',
            password='Password123!',
            is_staff=True,
        )
        self.cashier.groups.add(cajero_group)

        self.normal_user = User.objects.create_user(
            username='cliente_143',
            email='cliente143@test.com',
            password='Password123!',
            is_staff=False,
        )
        self.normal_user.groups.add(user_group)

        self.pyg = Currency.objects.create(code='PYG', name='Guaraní Paraguayo', symbol='Gs', decimals=0, is_active=True)
        self.usd = Currency.objects.create(code='USD', name='Dólar Estadounidense', symbol='$', decimals=2, is_active=True)
        self.rate = ExchangeRate.objects.create(
            base_currency=self.usd,
            target_currency=self.pyg,
            buy_rate=Decimal('7800.00'),
            sell_rate=Decimal('7900.00'),
            valid_from=timezone.now() - timezone.timedelta(days=1),
            is_active=True,
        )
        SegmentCommission.objects.create(
            segment=Cliente.Segmentacion.MINORISTA,
            commission_percentage=Decimal('0.00'),
            fixed_fee=Decimal('0.00'),
            spread_discount_percentage=Decimal('0.00'),
            is_active=True,
        )
        self.cliente = Cliente.objects.create(
            nombre='Cliente Contingencia S.A.',
            documento_ruc='80012345-7',
            correo='contingencia@test.com',
            segmentacion=Cliente.Segmentacion.MINORISTA,
            is_active=True,
        )
        self.entidad = EntidadFinanciera.objects.create(
            nombre='Caja Kiosco Central',
            tipo=EntidadFinanciera.TipoEntidad.BANCO,
            activo=True,
        )
        self.medio_pago = PaymentMethod.objects.create(
            cliente=self.cliente,
            tipo_medio=PaymentMethod.TipoMedio.EFECTIVO,
            entidad_bancaria=self.entidad,
            numero_cuenta='VENTANILLA-KIOSK',
            titular=self.cliente.nombre,
            activo=True,
        )
        self.medio_acred = ReceivingMethod.objects.create(
            cliente=self.cliente,
            entidad_bancaria=self.entidad,
            tipo_cuenta=ReceivingMethod.TipoCuenta.AHORRO,
            numero_cuenta='VENTANILLA-KIOSK',
            titular=self.cliente.nombre,
            activo=True,
        )
        self.register = CashRegister.objects.create(
            register_code='CAJA-KIOSK-143',
            name='Ventanilla Kiosco 143',
            branch_name='Casa Central',
            status=CashRegisterStatus.CLOSED,
            is_active=True,
        )
        self.shift = CashService.open_shift(
            cash_register=self.register,
            cashier=self.cashier,
            initial_balances={'PYG': '5000000', 'USD': '1000'},
        )

    def tearDown(self):
        reset_invoice_provider()

    @override_settings(
        FACTURA_SEGURA_LIVE_ENABLED=True,
        FACTURA_SEGURA_TOKEN='token-demo-143',
    )
    def test_kiosk_live_api_failure_completes_cash_and_registers_contingency(self):
        """
        Cuando la API real de FacturaSegura no responde durante una operación en Kiosco:
        1. La transacción se liquida (COMPLETADA).
        2. Se asientan los movimientos IN/OUT en la caja.
        3. La factura queda en CONTINGENCIA y encolada en InvoiceRetryQueue.
        """
        with patch.object(
            FacturaSeguraProvider,
            'emitir_factura',
            side_effect=InvoiceProviderError('Timeout conectando con apitest.facturasegura.com.py', status_code=504),
        ):
            response = self.client.post(reverse('kiosk:api_transact'), {
                'source_currency': 'PYG',
                'target_currency': 'USD',
                'amount': '790000',
                'amount_mode': 'source',
                'customer_id': self.cliente.id,
                'shift_id': self.shift.id,
            })

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertTrue(data['en_contingencia'])
        self.assertEqual(data['estado_sifen'], FacturaElectronica.EstadoSifen.CONTINGENCIA)
        self.assertEqual(data['cash_movements_count'], 2)

        tx = Transaction.objects.get(id=data['transaction_id'])
        self.assertEqual(tx.estado, Transaction.Estado.COMPLETADA)
        self.assertEqual(CashMovement.objects.filter(transaction=tx, shift=self.shift).count(), 2)

        factura = FacturaElectronica.objects.get(transaction=tx)
        self.assertEqual(factura.estado_sifen, FacturaElectronica.EstadoSifen.CONTINGENCIA)
        self.assertFalse(factura.es_simulada)
        self.assertIn('CONTINGENCIA SIFEN', factura.descripcion_sifen)
        self.assertTrue(factura.xml_firmado)
        self.assertTrue(bool(factura.archivo_pdf))

        legacy = ElectronicInvoice.objects.get(transaction=tx)
        self.assertEqual(legacy.estado, ElectronicInvoice.EstadoSifen.CONTINGENCIA)

        queue_entry = InvoiceRetryQueue.objects.get(factura=factura)
        self.assertEqual(queue_entry.status, InvoiceRetryQueue.EstadoCola.PENDIENTE)
        self.assertEqual(queue_entry.payload_snapshot.get('iTipEmi'), '2')
        self.assertIn('Timeout conectando', queue_entry.last_error)

    @override_settings(
        FACTURA_SEGURA_LIVE_ENABLED=True,
        FACTURA_SEGURA_TOKEN='token-demo-143',
    )
    def test_process_cash_payment_live_failure_activates_contingency_queue(self):
        """
        Verifica que TransactionService.process_cash_payment() complete el pago en caja
        y encole en CONTINGENCIA si FacturaSeguraProvider falla.
        """
        tx = Transaction.objects.create(
            cliente=self.cliente,
            usuario=self.cashier,
            tipo_operacion=Transaction.TipoOperacion.COMPRA,
            base_currency=self.usd,
            target_currency=self.pyg,
            exchange_rate=self.rate,
            tasa_base=Decimal('7900.00'),
            comision_segmento=Decimal('0.00'),
            tasa_neta=Decimal('7900.00'),
            monto_origen=Decimal('790000'),
            monto_destino=Decimal('100.00'),
            medio_pago_origen=self.medio_pago,
            medio_acreditacion_destino=self.medio_acred,
            estado=Transaction.Estado.PENDIENTE,
        )

        with patch.object(
            FacturaSeguraProvider,
            'emitir_factura',
            side_effect=InvoiceProviderError('PAC temporalmente fuera de línea', status_code=503),
        ):
            completed_tx = TransactionService.process_cash_payment(
                transaction_obj=tx,
                shift=self.shift,
                cashier=self.cashier,
                emitir_factura=True,
                currency_in=self.pyg,
                currency_out=self.usd,
            )

        self.assertEqual(completed_tx.estado, Transaction.Estado.COMPLETADA)
        self.assertEqual(CashMovement.objects.filter(transaction=completed_tx).count(), 2)
        factura = FacturaElectronica.objects.get(transaction=completed_tx)
        self.assertEqual(factura.estado_sifen, FacturaElectronica.EstadoSifen.CONTINGENCIA)
        self.assertTrue(InvoiceRetryQueue.objects.filter(factura=factura, status='PENDIENTE').exists())

    def test_retry_queue_backoff_exhaustion_and_subsequent_sync(self):
        """
        Verifica el ciclo de reintentos:
        - Fallos incrementan attempts, calculan next_retry_at y pasan a AGOTADA al alcanzar max_attempts.
        - Al sincronizar con un proveedor operativo, transiciona FacturaElectronica y ElectronicInvoice a APROBADO
          y marca la cola como SINCRONIZADA.
        """
        tx = Transaction.objects.create(
            cliente=self.cliente,
            usuario=self.cashier,
            tipo_operacion=Transaction.TipoOperacion.VENTA,
            base_currency=self.usd,
            target_currency=self.pyg,
            exchange_rate=self.rate,
            tasa_base=Decimal('7800.00'),
            comision_segmento=Decimal('0.00'),
            tasa_neta=Decimal('7800.00'),
            monto_origen=Decimal('100.00'),
            monto_destino=Decimal('780000'),
            medio_pago_origen=self.medio_pago,
            medio_acreditacion_destino=self.medio_acred,
            estado=Transaction.Estado.COMPLETADA,
        )

        res = InvoiceContingencyService.register_contingency(
            tx,
            error_message='Error inicial de red',
            max_attempts=2,
            es_simulada=False,
        )
        factura, queue_entry = res

        failing_mock = MagicMock(spec=MockInvoiceProvider)
        failing_mock.emitir_factura.side_effect = InvoiceProviderError('Sigue caído')

        # Primer reintento fallido -> PENDIENTE con backoff
        stats_1 = InvoiceContingencyService.process_retry_queue(force_due=True, provider=failing_mock)
        self.assertEqual(stats_1, {'processed': 1, 'succeeded': 0, 'failed': 1, 'exhausted': 0})
        queue_entry.refresh_from_db()
        self.assertEqual(queue_entry.status, InvoiceRetryQueue.EstadoCola.PENDIENTE)
        self.assertEqual(queue_entry.attempts, 1)
        self.assertGreater(queue_entry.next_retry_at, timezone.now())

        # Segundo reintento fallido -> AGOTADA
        stats_2 = InvoiceContingencyService.process_retry_queue(force_due=True, provider=failing_mock)
        self.assertEqual(stats_2, {'processed': 1, 'succeeded': 0, 'failed': 1, 'exhausted': 1})
        queue_entry.refresh_from_db()
        self.assertEqual(queue_entry.status, InvoiceRetryQueue.EstadoCola.AGOTADA)
        self.assertEqual(queue_entry.attempts, 2)

        # Recuperación manual / reenvío con proveedor sano -> SINCRONIZADA y APROBADO
        ok, _ = InvoiceContingencyService.sync_contingency_invoice(factura, provider=MockInvoiceProvider())
        self.assertTrue(ok)
        factura.refresh_from_db()
        queue_entry.refresh_from_db()
        self.assertEqual(factura.estado_sifen, FacturaElectronica.EstadoSifen.APROBADO)
        self.assertEqual(queue_entry.status, InvoiceRetryQueue.EstadoCola.SINCRONIZADA)
        self.assertIsNotNone(queue_entry.resolved_at)

    def test_contingency_dashboard_permissions_sync_ajax_and_management_command(self):
        """
        Verifica RBAC del tablero /invoicing/contingencia/, reintento AJAX en sync_sifen
        y ejecución por CLI del comando sync_sifen_contingencies.
        """
        tx = Transaction.objects.create(
            cliente=self.cliente,
            usuario=self.cashier,
            tipo_operacion=Transaction.TipoOperacion.VENTA,
            base_currency=self.usd,
            target_currency=self.pyg,
            exchange_rate=self.rate,
            tasa_base=Decimal('7800.00'),
            comision_segmento=Decimal('0.00'),
            tasa_neta=Decimal('7800.00'),
            monto_origen=Decimal('50.00'),
            monto_destino=Decimal('390000'),
            medio_pago_origen=self.medio_pago,
            medio_acreditacion_destino=self.medio_acred,
            estado=Transaction.Estado.COMPLETADA,
        )
        factura, _ = InvoiceContingencyService.register_contingency(tx, error_message='SIFEN offline')

        # Usuario sin rol staff/cajero no accede
        self.client.force_login(self.normal_user)
        resp_forbidden = self.client.get(reverse('invoicing:contingency_dashboard'))
        self.assertEqual(resp_forbidden.status_code, 403)

        # Cajero accede al tablero
        self.client.force_login(self.cashier)
        resp_ok = self.client.get(reverse('invoicing:contingency_dashboard'))
        self.assertEqual(resp_ok.status_code, 200)
        self.assertContains(resp_ok, factura.numero_factura)

        # Comando de gestión procesa la cola y sincroniza
        call_command('sync_sifen_contingencies', '--force')
        factura.refresh_from_db()
        self.assertEqual(factura.estado_sifen, FacturaElectronica.EstadoSifen.APROBADO)
        self.assertEqual(factura.retry_queue_entry.status, InvoiceRetryQueue.EstadoCola.SINCRONIZADA)

        # Nueva contingencia sincronizable vía endpoint AJAX sync_sifen
        tx2 = Transaction.objects.create(
            cliente=self.cliente,
            usuario=self.cashier,
            tipo_operacion=Transaction.TipoOperacion.VENTA,
            base_currency=self.usd,
            target_currency=self.pyg,
            exchange_rate=self.rate,
            tasa_base=Decimal('7800.00'),
            comision_segmento=Decimal('0.00'),
            tasa_neta=Decimal('7800.00'),
            monto_origen=Decimal('75.00'),
            monto_destino=Decimal('585000'),
            medio_pago_origen=self.medio_pago,
            medio_acreditacion_destino=self.medio_acred,
            estado=Transaction.Estado.COMPLETADA,
        )
        factura2, _ = InvoiceContingencyService.register_contingency(tx2, error_message='Error temporal')
        sync_resp = self.client.post(reverse('invoicing:sync_sifen', kwargs={'pk': factura2.pk}))
        self.assertEqual(sync_resp.status_code, 200)
        sync_data = sync_resp.json()
        self.assertTrue(sync_data['success'])
        self.assertEqual(sync_data['estado_sifen'], FacturaElectronica.EstadoSifen.APROBADO)
