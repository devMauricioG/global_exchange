"""
Pruebas unitarias e integración para el Tablero Interactivo de Control de
Ganancias y Evolución de Tasas (SCRUM-152).
"""

from datetime import timedelta
from decimal import Decimal
import json
import re

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.cash.models import CashMovement, CashRegister, CashShift, MovementFlow, MovementType
from customers.models import Cliente
from payments.models import EntidadFinanciera, PaymentMethod, ReceivingMethod
from rates.models import Currency, ExchangeRate, SegmentCommission
from transactions.models import Transaction

User = get_user_model()


class ProfitDashboardScrum152Test(TestCase):
    """Valida el tablero Chart.js, RBAC, selector de pares de tasas y propagación de filtros."""

    @classmethod
    def setUpTestData(cls):
        cls.group_admin, _ = Group.objects.get_or_create(name='admin')
        cls.group_operator, _ = Group.objects.get_or_create(name='operator')
        cls.group_cajero, _ = Group.objects.get_or_create(name='cajero')
        cls.group_user, _ = Group.objects.get_or_create(name='user')

        cls.admin_user = User.objects.create_user(username='dash152_admin', password='Password123!')
        cls.admin_user.groups.add(cls.group_admin)

        cls.operator_user = User.objects.create_user(username='dash152_op', password='Password123!')
        cls.operator_user.groups.add(cls.group_operator)

        cls.cajero_user = User.objects.create_user(username='dash152_cajero', password='Password123!')
        cls.cajero_user.groups.add(cls.group_cajero)

        cls.normal_user = User.objects.create_user(username='dash152_user', password='Password123!')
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

        now = timezone.now()
        cls.rate_usd = ExchangeRate.objects.create(
            base_currency=cls.usd,
            target_currency=cls.pyg,
            buy_rate=Decimal('7800.000000'),
            sell_rate=Decimal('7900.000000'),
            valid_from=now - timedelta(days=2),
            is_active=True,
        )
        cls.rate_eur = ExchangeRate.objects.create(
            base_currency=cls.eur,
            target_currency=cls.pyg,
            buy_rate=Decimal('8400.000000'),
            sell_rate=Decimal('8600.000000'),
            valid_from=now - timedelta(days=1),
            is_active=True,
        )

        SegmentCommission.objects.update_or_create(
            segment=Cliente.Segmentacion.MINORISTA,
            defaults={
                'commission_percentage': Decimal('1.00'),
                'fixed_fee': Decimal('0.00'),
                'spread_discount_percentage': Decimal('0.00'),
                'is_active': True,
            },
        )

        cls.cliente = Cliente.objects.create(
            nombre='Cliente Dashboard 152',
            documento_ruc='5555555-5',
            correo='dash152@example.com',
            segmentacion=Cliente.Segmentacion.MINORISTA,
        )
        cls.entidad, _ = EntidadFinanciera.objects.get_or_create(
            nombre='Banco Dashboard 152',
            defaults={'tipo': EntidadFinanciera.TipoEntidad.BANCO, 'activo': True},
        )
        cls.pm = PaymentMethod.objects.create(
            cliente=cls.cliente,
            tipo_medio=PaymentMethod.TipoMedio.EFECTIVO,
            entidad_bancaria=cls.entidad,
            numero_cuenta='CAJA-152',
            titular='Cliente Dashboard 152',
        )
        cls.rm = ReceivingMethod.objects.create(
            cliente=cls.cliente,
            entidad_bancaria=cls.entidad,
            tipo_cuenta=ReceivingMethod.TipoCuenta.AHORRO,
            numero_cuenta='CAJA-152',
            titular='Cliente Dashboard 152',
        )

        cls.register = CashRegister.objects.create(
            register_code='CAJA-D152',
            name='Caja Dashboard',
            branch_name='Casa Central',
            is_active=True,
        )
        cls.shift = CashShift.objects.create(
            cash_register=cls.register,
            cashier=cls.cajero_user,
            shift_number='SHIFT-152-001',
            initial_balances_json={'PYG': '10000000.0000'},
        )

        cls.tx = Transaction.objects.create(
            codigo_referencia='TX-152-001',
            cliente=cls.cliente,
            tipo_operacion=Transaction.TipoOperacion.COMPRA,
            base_currency=cls.usd,
            target_currency=cls.pyg,
            exchange_rate=cls.rate_usd,
            tasa_base=Decimal('7900.000000'),
            comision_segmento=Decimal('39500.00'),
            tasa_neta=Decimal('7979.000000'),
            monto_origen=Decimal('3989500.00'),
            monto_destino=Decimal('500.00'),
            medio_pago_origen=cls.pm,
            medio_acreditacion_destino=cls.rm,
            estado=Transaction.Estado.COMPLETADA,
            fecha_pago=now,
            pasarela_pago='EFECTIVO',
        )
        CashMovement.objects.create(
            shift=cls.shift,
            movement_type=MovementType.TRANSACTION_IN,
            flow=MovementFlow.IN,
            currency=cls.pyg,
            amount=Decimal('3989500.0000'),
            previous_balance=Decimal('10000000.0000'),
            resulting_balance=Decimal('13989500.0000'),
            transaction=cls.tx,
            concept='Cobro TX-152-001',
            cashier=cls.cajero_user,
        )

    def test_dashboard_profits_rbac_protection(self):
        """Solo usuarios con rol admin u operator acceden al tablero de ganancias."""
        url = reverse('transactions:dashboard_profits')

        self.assertEqual(self.client.get(url).status_code, 302)

        self.client.force_login(self.normal_user)
        self.assertEqual(self.client.get(url).status_code, 302)

        self.client.force_login(self.cajero_user)
        self.assertEqual(self.client.get(url).status_code, 302)

        self.client.force_login(self.operator_user)
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertTemplateUsed(resp, 'transactions/dashboard_profits.html')

    def test_dashboard_renders_chartjs_canvases_and_initial_json(self):
        """Valida carga de Chart.js, 5 canvas responsivos, KPIs y payload JSON embebido."""
        self.client.force_login(self.admin_user)
        url = reverse('transactions:dashboard_profits')
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)

        html = resp.content.decode('utf-8')
        self.assertIn('chart.umd.min.js', html)
        for canvas_id in (
            'profitTrendChart',
            'volumeTrendChart',
            'rateEvolutionChart',
            'segmentProfitChart',
            'branchProfitChart',
        ):
            self.assertIn(f'id="{canvas_id}"', html)

        self.assertIn('Tablero de Ganancias', html)
        self.assertIn(reverse('transactions:analytics_export_csv'), html)
        self.assertIn(reverse('transactions:analytics_export_pdf'), html)
        self.assertIn(reverse('transactions:analytics_report'), html)

        # Extraer json_script embebido
        match = re.search(
            r'<script id="profit-dashboard-initial-data" type="application/json">(.*?)</script>',
            html,
            re.DOTALL,
        )
        self.assertIsNotNone(match)
        payload = json.loads(match.group(1))
        self.assertTrue(payload['success'])
        self.assertEqual(payload['kpis']['analyzed_count'], 1)
        self.assertEqual(payload['kpis']['total_volume_pyg'], 3989500.0)
        # spread 100 -> unit margin 50 * 500 USD = 25,000 + 39,500 comision = 64,500
        self.assertEqual(payload['kpis']['total_spread_gain_pyg'], 25000.0)
        self.assertEqual(payload['kpis']['total_commission_pyg'], 39500.0)
        self.assertEqual(payload['kpis']['total_profit_pyg'], 64500.0)
        self.assertIn('USD/PYG', payload['available_rate_pairs'])
        self.assertIn('EUR/PYG', payload['available_rate_pairs'])

    def test_rate_pair_filter_in_dashboard_and_analytics_api(self):
        """Valida selector rate_pair para la serie histórica de cotizaciones y propagación en exports."""
        self.client.force_login(self.operator_user)

        dash_resp = self.client.get(
            reverse('transactions:dashboard_profits'),
            {'rate_pair': 'EUR/PYG', 'moneda': 'USD'},
        )
        self.assertEqual(dash_resp.status_code, 200)
        self.assertIn('?rate_pair=EUR%2FPYG&amp;moneda=USD', dash_resp.content.decode('utf-8'))

        api_resp = self.client.get(reverse('transactions:api_analytics'), {'rate_pair': 'EUR/PYG'})
        self.assertEqual(api_resp.status_code, 200)
        data = json.loads(api_resp.content.decode('utf-8'))
        self.assertEqual(data['filters']['rate_pair'], 'EUR/PYG')
        self.assertEqual(len(data['rate_evolution']), 1)
        self.assertEqual(data['rate_evolution'][0]['pair'], 'EUR/PYG')
        self.assertEqual(data['rate_evolution'][0]['buy_rate'], 8400.0)
        self.assertEqual(data['rate_evolution'][0]['sell_rate'], 8600.0)
        self.assertEqual(data['rate_evolution'][0]['spread'], 200.0)
