"""
Pruebas unitarias e integración para el módulo de Reportes Analíticos y
Rentabilidad Cambiaria (SCRUM-151).
"""

from datetime import timedelta
from decimal import Decimal
import json

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.cash.models import CashMovement, CashRegister, CashShift, MovementFlow, MovementType
from customers.models import Cliente
from payments.models import EntidadFinanciera, PaymentMethod, ReceivingMethod
from rates.models import Currency, ExchangeRate, SegmentCommission
from transactions.analytics import TransactionAnalyticsService
from transactions.models import Transaction

User = get_user_model()


class TransactionAnalyticsScrum151Test(TestCase):
    """Valida cálculos de rentabilidad, filtros temporales/sucursal, RBAC y exportaciones CSV/PDF."""

    @classmethod
    def setUpTestData(cls):
        cls.group_admin, _ = Group.objects.get_or_create(name='admin')
        cls.group_operator, _ = Group.objects.get_or_create(name='operator')
        cls.group_cajero, _ = Group.objects.get_or_create(name='cajero')
        cls.group_user, _ = Group.objects.get_or_create(name='user')

        cls.admin_user = User.objects.create_user(username='analytics_admin', password='Password123!')
        cls.admin_user.groups.add(cls.group_admin)

        cls.operator_user = User.objects.create_user(username='analytics_op', password='Password123!')
        cls.operator_user.groups.add(cls.group_operator)

        cls.cajero_user = User.objects.create_user(username='analytics_cajero', password='Password123!')
        cls.cajero_user.groups.add(cls.group_cajero)

        cls.normal_user = User.objects.create_user(username='analytics_client', password='Password123!')
        cls.normal_user.groups.add(cls.group_user)

        cls.pyg, _ = Currency.objects.update_or_create(
            code='PYG',
            defaults={'name': 'Guaraní', 'symbol': '₲', 'decimals': 0, 'is_active': True},
        )
        cls.usd, _ = Currency.objects.update_or_create(
            code='USD',
            defaults={'name': 'Dólar', 'symbol': '$', 'decimals': 2, 'is_active': True},
        )
        cls.eur, _ = Currency.objects.update_or_create(
            code='EUR',
            defaults={'name': 'Euro', 'symbol': '€', 'decimals': 2, 'is_active': True},
        )

        # Tasas: USD/PYG spread = 100 (buy 7800, sell 7900), EUR/PYG spread = 200 (buy 8400, sell 8600)
        cls.rate_usd = ExchangeRate.objects.create(
            base_currency=cls.usd,
            target_currency=cls.pyg,
            buy_rate=Decimal('7800.000000'),
            sell_rate=Decimal('7900.000000'),
            is_active=True,
        )
        cls.rate_eur = ExchangeRate.objects.create(
            base_currency=cls.eur,
            target_currency=cls.pyg,
            buy_rate=Decimal('8400.000000'),
            sell_rate=Decimal('8600.000000'),
            is_active=True,
        )

        # Descuento de spread por segmento: MIN 0%, VIP 50%
        SegmentCommission.objects.update_or_create(
            segment=Cliente.Segmentacion.MINORISTA,
            defaults={
                'commission_percentage': Decimal('1.00'),
                'fixed_fee': Decimal('0.00'),
                'spread_discount_percentage': Decimal('0.00'),
                'is_active': True,
            },
        )
        SegmentCommission.objects.update_or_create(
            segment=Cliente.Segmentacion.VIP,
            defaults={
                'commission_percentage': Decimal('0.20'),
                'fixed_fee': Decimal('0.00'),
                'spread_discount_percentage': Decimal('50.00'),
                'is_active': True,
            },
        )

        cls.cli_min = Cliente.objects.create(
            nombre='Cliente Minorista Uno',
            documento_ruc='1111111-1',
            correo='min151@example.com',
            segmentacion=Cliente.Segmentacion.MINORISTA,
        )
        cls.cli_vip = Cliente.objects.create(
            nombre='Cliente VIP Uno',
            documento_ruc='2222222-2',
            correo='vip151@example.com',
            segmentacion=Cliente.Segmentacion.VIP,
        )

        cls.entidad, _ = EntidadFinanciera.objects.get_or_create(
            nombre='Banco Analítico 151',
            defaults={'tipo': EntidadFinanciera.TipoEntidad.BANCO, 'activo': True},
        )
        cls.pm_min = PaymentMethod.objects.create(
            cliente=cls.cli_min,
            tipo_medio=PaymentMethod.TipoMedio.EFECTIVO,
            entidad_bancaria=cls.entidad,
            numero_cuenta='VENTANILLA-151',
            titular='Cliente Minorista Uno',
        )
        cls.rm_min = ReceivingMethod.objects.create(
            cliente=cls.cli_min,
            entidad_bancaria=cls.entidad,
            tipo_cuenta=ReceivingMethod.TipoCuenta.AHORRO,
            numero_cuenta='VENTANILLA-151',
            titular='Cliente Minorista Uno',
        )
        cls.pm_vip = PaymentMethod.objects.create(
            cliente=cls.cli_vip,
            tipo_medio=PaymentMethod.TipoMedio.TRANSFERENCIA,
            entidad_bancaria=cls.entidad,
            tipo_cuenta_bancaria=PaymentMethod.TipoCuentaBancaria.CORRIENTE,
            numero_cuenta='CTA-VIP-151',
            titular='Cliente VIP Uno',
        )
        cls.rm_vip = ReceivingMethod.objects.create(
            cliente=cls.cli_vip,
            entidad_bancaria=cls.entidad,
            tipo_cuenta=ReceivingMethod.TipoCuenta.CORRIENTE,
            numero_cuenta='CTA-VIP-151',
            titular='Cliente VIP Uno',
        )

        cls.register = CashRegister.objects.create(
            register_code='CAJA-M151',
            name='Ventanilla Analytics',
            branch_name='Sucursal Villa Morra',
            is_active=True,
        )
        cls.shift = CashShift.objects.create(
            cash_register=cls.register,
            cashier=cls.cajero_user,
            shift_number='SHIFT-151-001',
            initial_balances_json={'PYG': '50000000.0000', 'USD': '10000.0000'},
        )

        now = timezone.now()
        old_date = now - timedelta(days=45)

        # TX 1: COMPRA 1000 USD por Minorista (hoy, presencial en Sucursal Villa Morra)
        # spread = 100, discount = 0% -> unit_margin = 50 -> spread_gain = 1000 * 50 = 50,000 PYG
        # commission = 79,000 PYG -> total_profit = 129,000 PYG
        cls.tx_min = Transaction.objects.create(
            codigo_referencia='TX-151-001',
            cliente=cls.cli_min,
            tipo_operacion=Transaction.TipoOperacion.COMPRA,
            base_currency=cls.usd,
            target_currency=cls.pyg,
            exchange_rate=cls.rate_usd,
            tasa_base=Decimal('7900.000000'),
            comision_segmento=Decimal('79000.00'),
            tasa_neta=Decimal('7979.000000'),
            monto_origen=Decimal('7979000.00'),
            monto_destino=Decimal('1000.00'),
            medio_pago_origen=cls.pm_min,
            medio_acreditacion_destino=cls.rm_min,
            estado=Transaction.Estado.COMPLETADA,
            fecha_pago=now,
            pasarela_pago='EFECTIVO',
        )
        CashMovement.objects.create(
            shift=cls.shift,
            movement_type=MovementType.TRANSACTION_IN,
            flow=MovementFlow.IN,
            currency=cls.pyg,
            amount=Decimal('7979000.0000'),
            previous_balance=Decimal('50000000.0000'),
            resulting_balance=Decimal('57979000.0000'),
            transaction=cls.tx_min,
            concept='Cobro TX-151-001',
            cashier=cls.cajero_user,
        )

        # TX 2: VENTA 2000 EUR por VIP (hace 45 días, Canal Online SIPAP)
        # spread = 200, discount = 50% -> eff_spread = 100 -> unit_margin = 50 -> spread_gain = 2000 * 50 = 100,000 PYG
        # commission = 33,600 PYG -> total_profit = 133,600 PYG
        cls.tx_vip = Transaction.objects.create(
            codigo_referencia='TX-151-002',
            cliente=cls.cli_vip,
            tipo_operacion=Transaction.TipoOperacion.VENTA,
            base_currency=cls.eur,
            target_currency=cls.pyg,
            exchange_rate=cls.rate_eur,
            tasa_base=Decimal('8400.000000'),
            comision_segmento=Decimal('33600.00'),
            tasa_neta=Decimal('8383.200000'),
            monto_origen=Decimal('2000.00'),
            monto_destino=Decimal('16766400.00'),
            medio_pago_origen=cls.pm_vip,
            medio_acreditacion_destino=cls.rm_vip,
            estado=Transaction.Estado.COMPLETADA,
            fecha_pago=old_date,
            pasarela_pago='SIPAP',
        )

        # TX 3: PENDIENTE (no entra en KPIs por defecto de estado=COMPLETADA)
        cls.tx_pending = Transaction.objects.create(
            codigo_referencia='TX-151-003',
            cliente=cls.cli_min,
            tipo_operacion=Transaction.TipoOperacion.COMPRA,
            base_currency=cls.usd,
            target_currency=cls.pyg,
            exchange_rate=cls.rate_usd,
            tasa_base=Decimal('7900.000000'),
            comision_segmento=Decimal('7900.00'),
            tasa_neta=Decimal('7979.000000'),
            monto_origen=Decimal('797900.00'),
            monto_destino=Decimal('100.00'),
            medio_pago_origen=cls.pm_min,
            medio_acreditacion_destino=cls.rm_min,
            estado=Transaction.Estado.PENDIENTE,
        )

    def test_aggregated_profitability_and_segment_breakdown(self):
        """Valida volumen, spread efectivo con descuento por segmento y comisiones agregadas."""
        report = TransactionAnalyticsService.get_analytics_report({'period': 'all'})
        kpis = report['kpis']

        self.assertEqual(kpis['analyzed_count'], 2)
        self.assertEqual(kpis['completed_count'], 2)
        self.assertEqual(kpis['pending_count'], 1)
        self.assertEqual(kpis['buy_count'], 1)
        self.assertEqual(kpis['sell_count'], 1)

        # Volumen = 7,979,000 + 16,766,400 = 24,745,400
        self.assertEqual(kpis['total_volume_pyg'], Decimal('24745400.00'))
        # Spread = 50,000 (MIN) + 100,000 (VIP con 50% desc.) = 150,000
        self.assertEqual(kpis['total_spread_gain_pyg'], Decimal('150000.00'))
        # Comisiones = 79,000 + 33,600 = 112,600
        self.assertEqual(kpis['total_commission_pyg'], Decimal('112600.00'))
        # Utilidad total = 262,600
        self.assertEqual(kpis['total_profit_pyg'], Decimal('262600.00'))

        seg_map = {row['segment_code']: row for row in report['by_segment']}
        self.assertEqual(seg_map['MIN']['tx_count'], 1)
        self.assertEqual(seg_map['MIN']['spread_gain_pyg'], Decimal('50000.00'))
        self.assertEqual(seg_map['MIN']['commission_pyg'], Decimal('79000.00'))
        self.assertEqual(seg_map['VIP']['tx_count'], 1)
        self.assertEqual(seg_map['VIP']['spread_gain_pyg'], Decimal('100000.00'))
        self.assertEqual(seg_map['VIP']['commission_pyg'], Decimal('33600.00'))

    def test_filters_temporal_currency_and_branch(self):
        """Valida filtrado temporal (30d), por divisa (EUR), por sucursal física y por canal ONLINE."""
        r_30d = TransactionAnalyticsService.get_analytics_report({'period': '30d'})
        self.assertEqual(r_30d['kpis']['analyzed_count'], 1)
        self.assertEqual(r_30d['kpis']['total_volume_pyg'], Decimal('7979000.00'))

        r_eur = TransactionAnalyticsService.get_analytics_report({'moneda': 'EUR'})
        self.assertEqual(r_eur['kpis']['analyzed_count'], 1)
        self.assertEqual(r_eur['kpis']['total_spread_gain_pyg'], Decimal('100000.00'))

        r_branch = TransactionAnalyticsService.get_analytics_report({'sucursal': 'Sucursal Villa Morra'})
        self.assertEqual(r_branch['kpis']['analyzed_count'], 1)
        self.assertEqual(r_branch['by_branch'][0]['register_code'], 'CAJA-M151')

        r_online = TransactionAnalyticsService.get_analytics_report({'sucursal': 'ONLINE'})
        self.assertEqual(r_online['kpis']['analyzed_count'], 1)
        self.assertEqual(r_online['by_branch'][0]['register_code'], 'SIPAP')

    def test_rbac_access_and_api_json(self):
        """Solo admin y operator acceden a reportes HTML/API/Export; user y cajero son restringidos."""
        report_url = reverse('transactions:analytics_report')
        api_url = reverse('transactions:api_analytics')

        # Anónimo
        self.assertEqual(self.client.get(report_url).status_code, 302)
        self.assertEqual(self.client.get(api_url).status_code, 401)

        # Cliente estándar -> denegado
        self.client.force_login(self.normal_user)
        self.assertEqual(self.client.get(report_url).status_code, 302)
        self.assertEqual(self.client.get(api_url).status_code, 403)

        # Cajero -> denegado para inteligencia financiera gerencial
        self.client.force_login(self.cajero_user)
        self.assertEqual(self.client.get(api_url).status_code, 403)

        # Operador -> permitido
        self.client.force_login(self.operator_user)
        html_resp = self.client.get(report_url)
        self.assertEqual(html_resp.status_code, 200)
        self.assertContains(html_resp, 'Reportes Analíticos y Rentabilidad Cambiaria')
        self.assertContains(html_resp, '24.745.400')

        api_resp = self.client.get(api_url, {'segmento': 'VIP'})
        self.assertEqual(api_resp.status_code, 200)
        data = json.loads(api_resp.content.decode('utf-8'))
        self.assertTrue(data['success'])
        self.assertEqual(data['kpis']['analyzed_count'], 1)
        self.assertEqual(data['kpis']['total_spread_gain_pyg'], 100000.0)
        self.assertGreaterEqual(len(data['daily_series']), 1)

    def test_csv_and_pdf_export_endpoints(self):
        """Valida que los endpoints CSV y PDF devuelvan archivos descargables íntegros con filtros aplicados."""
        self.client.force_login(self.admin_user)

        csv_resp = self.client.get(reverse('transactions:analytics_export_csv'), {'moneda': 'USD'})
        self.assertEqual(csv_resp.status_code, 200)
        self.assertIn('text/csv', csv_resp['Content-Type'])
        csv_text = csv_resp.content.decode('utf-8')
        self.assertIn('TX-151-001', csv_text)
        self.assertNotIn('TX-151-002', csv_text)

        pdf_resp = self.client.get(reverse('transactions:analytics_export_pdf'))
        self.assertEqual(pdf_resp.status_code, 200)
        self.assertEqual(pdf_resp['Content-Type'], 'application/pdf')
        self.assertTrue(pdf_resp.content.startswith(b'%PDF-1.4'))
        self.assertIn(b'%%EOF', pdf_resp.content)
