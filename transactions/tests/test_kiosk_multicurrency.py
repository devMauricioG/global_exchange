"""
Pruebas Unitarias y de Integración para Selector Dinámico Multidivisa y Cotización Cruzada en Kiosco (SCRUM-136).

Verifica:
1. Renderizado dinámico de todas las divisas activas (origen y destino) en `/kiosk/`.
2. Cotizaciones directas e inversas con `source_currency`, `target_currency` y `amount_mode` (`source` / `target`).
3. Cotización cruzada automática vía moneda pivote (`PYG` u otra divisa puente cuando no hay tasa contra PYG).
4. Aplicación de comisiones y descuentos de spread por segmento en tasas cruzadas.
5. Validación de pares inválidos (`source == target`) o divisas sin ruta.
6. Formalización y persistencia transaccional en `/kiosk/api/transact/` con emisión de KuDE.
"""

from decimal import Decimal
import json
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from customers.models import Cliente
from rates.models import Currency, ExchangeRate, SegmentCommission
from transactions.models import FacturaSeguraConfig, Transaction


class KioskMultiCurrencyCrossRateTests(TestCase):
    """Suite de pruebas para cotización multidivisa y cruzada en el módulo Kiosco (SCRUM-136)."""

    def setUp(self):
        self.client = Client()
        cfg = FacturaSeguraConfig.get_config()
        cfg.total_quota = 500
        cfg.used_quota = 0
        cfg.test_quota_reserved = 10
        cfg.test_quota_used = 0
        cfg.save()

        self.pyg = Currency.objects.create(code='PYG', name='Guaraní Paraguayo', symbol='Gs', decimals=0, is_active=True)
        self.usd = Currency.objects.create(code='USD', name='Dólar Estadounidense', symbol='$', decimals=2, is_active=True)
        self.eur = Currency.objects.create(code='EUR', name='Euro', symbol='€', decimals=2, is_active=True)
        self.brl = Currency.objects.create(code='BRL', name='Real Brasileño', symbol='R$', decimals=2, is_active=True)

        now = timezone.now()
        self.rate_usd_pyg = ExchangeRate.objects.create(
            base_currency=self.usd,
            target_currency=self.pyg,
            buy_rate=Decimal('7800.00'),
            sell_rate=Decimal('7900.00'),
            valid_from=now - timezone.timedelta(days=1),
            is_active=True,
        )
        self.rate_eur_pyg = ExchangeRate.objects.create(
            base_currency=self.eur,
            target_currency=self.pyg,
            buy_rate=Decimal('8400.00'),
            sell_rate=Decimal('8600.00'),
            valid_from=now - timezone.timedelta(days=1),
            is_active=True,
        )
        self.rate_brl_pyg = ExchangeRate.objects.create(
            base_currency=self.brl,
            target_currency=self.pyg,
            buy_rate=Decimal('1400.00'),
            sell_rate=Decimal('1480.00'),
            valid_from=now - timezone.timedelta(days=1),
            is_active=True,
        )

        self.comm_min = SegmentCommission.objects.create(
            segment=Cliente.Segmentacion.MINORISTA,
            commission_percentage=Decimal('1.00'),
            fixed_fee=Decimal('0.00'),
            spread_discount_percentage=Decimal('0.00'),
            is_active=True,
        )
        self.comm_vip = SegmentCommission.objects.create(
            segment=Cliente.Segmentacion.VIP,
            commission_percentage=Decimal('0.00'),
            fixed_fee=Decimal('0.00'),
            spread_discount_percentage=Decimal('0.00'),
            is_active=True,
        )

        self.cliente_min = Cliente.objects.create(
            nombre='Cliente Minorista Kiosco',
            documento_ruc='1122334-5',
            correo='min.kiosk@test.com',
            segmentacion=Cliente.Segmentacion.MINORISTA,
            is_active=True,
        )
        self.cliente_vip = Cliente.objects.create(
            nombre='Cliente VIP Kiosco',
            documento_ruc='9988776-1',
            correo='vip.kiosk@test.com',
            segmentacion=Cliente.Segmentacion.VIP,
            is_active=True,
        )

    def test_kiosk_home_renders_dynamic_multicurrency_selector(self):
        """Verifica que /kiosk/ renderice selectores de origen/destino con todas las divisas y swap."""
        response = self.client.get(reverse('kiosk:home'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'kiosk/kiosk_home.html')
        self.assertContains(response, 'sourceCurrenciesGrid')
        self.assertContains(response, 'targetCurrenciesGrid')
        self.assertContains(response, 'btnSwapCurrencies')
        self.assertContains(response, 'crossRateBanner')
        for code in ('PYG', 'USD', 'EUR', 'BRL'):
            self.assertContains(response, code)

    def test_kiosk_quote_rejects_identical_source_and_target(self):
        """Verifica que seleccionar la misma divisa en origen y destino devuelva HTTP 400."""
        response = self.client.get(reverse('kiosk:api_quote'), {
            'source_currency': 'USD',
            'target_currency': 'USD',
            'amount': '100',
        })
        self.assertEqual(response.status_code, 400)
        data = response.json()
        self.assertFalse(data['success'])
        self.assertIn('distintas', data['error'])

    def test_kiosk_quote_direct_usd_to_pyg_source_mode(self):
        """Verifica cotización directa USD -> PYG indicando monto entregado en USD."""
        response = self.client.get(reverse('kiosk:api_quote'), {
            'source_currency': 'USD',
            'target_currency': 'PYG',
            'amount': '100',
            'amount_mode': 'source',
        })
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertFalse(data['is_cross_rate'])
        self.assertEqual(data['moneda_origen'], 'USD')
        self.assertEqual(data['moneda_destino'], 'PYG')
        self.assertEqual(Decimal(data['monto_origen']), Decimal('100.00'))
        # 100 * 7800 = 780000 - 1% (7800) = 772200
        self.assertEqual(Decimal(data['monto_destino']), Decimal('772200'))

    def test_kiosk_quote_direct_usd_to_pyg_target_mode(self):
        """Verifica cotización directa USD -> PYG indicando monto neto deseado en PYG."""
        response = self.client.get(reverse('kiosk:api_quote'), {
            'source_currency': 'USD',
            'target_currency': 'PYG',
            'amount': '772200',
            'amount_mode': 'target',
        })
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertEqual(Decimal(data['monto_destino']), Decimal('772200'))
        self.assertEqual(Decimal(data['monto_origen']), Decimal('100.00'))

    def test_kiosk_quote_inverse_pyg_to_usd_source_mode(self):
        """Verifica cotización PYG -> USD ingresando exactamente el monto en guaraníes a entregar."""
        response = self.client.get(reverse('kiosk:api_quote'), {
            'source_currency': 'PYG',
            'target_currency': 'USD',
            'amount': '797900',
            'amount_mode': 'source',
        })
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertFalse(data['is_cross_rate'])
        self.assertEqual(data['moneda_origen'], 'PYG')
        self.assertEqual(data['moneda_destino'], 'USD')
        self.assertEqual(Decimal(data['monto_origen']), Decimal('797900'))
        # 797900 / 1.01 = 790000; 790000 / 7900 = 100.00 USD
        self.assertEqual(Decimal(data['monto_destino']), Decimal('100.00'))

    def test_kiosk_quote_cross_rate_eur_to_usd_source_mode(self):
        """Verifica cotización cruzada automática EUR -> PYG -> USD con monto en EUR."""
        response = self.client.get(reverse('kiosk:api_quote'), {
            'source_currency': 'EUR',
            'target_currency': 'USD',
            'amount': '100',
            'amount_mode': 'source',
        })
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertTrue(data['is_cross_rate'])
        self.assertEqual(data['pivot_currency'], 'PYG')
        self.assertEqual(data['rate_route'], 'EUR → PYG → USD')
        self.assertEqual(len(data['legs']), 2)
        self.assertEqual(data['moneda_origen'], 'EUR')
        self.assertEqual(data['moneda_destino'], 'USD')
        self.assertEqual(Decimal(data['monto_origen']), Decimal('100.00'))
        # 100 * 8400 = 840000; -1% = 831600; 831600 / 7900 = 105.27 USD
        self.assertEqual(Decimal(data['monto_destino']), Decimal('105.27'))

    def test_kiosk_quote_cross_rate_brl_to_eur_target_mode_vip(self):
        """Verifica cotización cruzada BRL -> PYG -> EUR en modo target para cliente VIP (0% comisión)."""
        response = self.client.get(reverse('kiosk:api_quote'), {
            'source_currency': 'BRL',
            'target_currency': 'EUR',
            'amount': '100',
            'amount_mode': 'target',
            'customer_ruc': self.cliente_vip.documento_ruc,
        })
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertTrue(data['is_cross_rate'])
        self.assertEqual(data['pivot_currency'], 'PYG')
        self.assertEqual(data['rate_route'], 'BRL → PYG → EUR')
        self.assertEqual(Decimal(data['monto_destino']), Decimal('100.00'))
        # 100 EUR * 8600 PYG/EUR = 860000 PYG; 860000 / 1400 PYG/BRL = 614.29 BRL
        self.assertEqual(Decimal(data['monto_origen']), Decimal('614.29'))

    def test_kiosk_quote_cross_rate_non_pyg_pivot_fallback(self):
        """Verifica resolución de tasa cruzada cuando el pivote disponible no es PYG (ej. USD)."""
        gbp = Currency.objects.create(code='GBP', name='Libra Esterlina', symbol='£', decimals=2, is_active=True)
        chf = Currency.objects.create(code='CHF', name='Franco Suizo', symbol='Fr', decimals=2, is_active=True)
        now = timezone.now()
        # Solo existen GBP/USD y CHF/USD (sin tasa contra PYG para GBP ni CHF)
        ExchangeRate.objects.create(
            base_currency=gbp,
            target_currency=self.usd,
            buy_rate=Decimal('1.25'),
            sell_rate=Decimal('1.28'),
            valid_from=now - timezone.timedelta(days=1),
            is_active=True,
        )
        ExchangeRate.objects.create(
            base_currency=chf,
            target_currency=self.usd,
            buy_rate=Decimal('1.10'),
            sell_rate=Decimal('1.12'),
            valid_from=now - timezone.timedelta(days=1),
            is_active=True,
        )

        response = self.client.get(reverse('kiosk:api_quote'), {
            'source_currency': 'GBP',
            'target_currency': 'CHF',
            'amount': '100',
            'amount_mode': 'source',
            'customer_ruc': self.cliente_vip.documento_ruc,
        })
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertTrue(data['is_cross_rate'])
        self.assertEqual(data['pivot_currency'], 'USD')
        self.assertEqual(data['rate_route'], 'GBP → USD → CHF')
        # 100 * 1.25 / 1.12 = 111.61 CHF
        self.assertEqual(Decimal(data['monto_destino']), Decimal('111.61'))

    def test_kiosk_transact_cross_currency_eur_to_usd(self):
        """Verifica formalización y emisión de KuDE para una operación cruzada EUR -> USD."""
        response = self.client.post(reverse('kiosk:api_transact'), {
            'source_currency': 'EUR',
            'target_currency': 'USD',
            'amount': '100',
            'amount_mode': 'source',
            'customer_id': self.cliente_min.id,
            'is_test': 'true',
        })
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertTrue(data['is_cross_rate'])
        self.assertEqual(data['rate_route'], 'EUR → PYG → USD')
        self.assertEqual(data['moneda_origen'], 'EUR')
        self.assertEqual(data['moneda_destino'], 'USD')
        self.assertEqual(len(data['cdc']), 44)

        tx = Transaction.objects.get(id=data['transaction_id'])
        self.assertEqual(tx.estado, Transaction.Estado.COMPLETADA)
        self.assertEqual(tx.moneda_origen.code, 'EUR')
        self.assertEqual(tx.moneda_destino.code, 'USD')
        self.assertEqual(tx.monto_origen, Decimal('100.00'))
        self.assertEqual(tx.monto_destino, Decimal('105.27'))
        self.assertIn('Cotización Cruzada', tx.observaciones)
        self.assertTrue(tx.has_kude)

    def test_kiosk_transact_pyg_to_usd_source_mode(self):
        """Verifica formalización en Kiosco cuando el cliente entrega PYG y recibe USD."""
        response = self.client.post(reverse('kiosk:api_transact'), {
            'source_currency': 'PYG',
            'target_currency': 'USD',
            'amount': '797900',
            'amount_mode': 'source',
            'customer_id': self.cliente_min.id,
            'is_test': 'true',
        })
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertFalse(data['is_cross_rate'])
        self.assertEqual(data['moneda_origen'], 'PYG')
        self.assertEqual(data['moneda_destino'], 'USD')

        tx = Transaction.objects.get(id=data['transaction_id'])
        self.assertEqual(tx.moneda_origen.code, 'PYG')
        self.assertEqual(tx.moneda_destino.code, 'USD')
        self.assertEqual(tx.monto_origen, Decimal('797900.00'))
        self.assertEqual(tx.monto_destino, Decimal('100.00'))
        self.assertTrue(tx.has_kude)

    def test_kiosk_quote_direct_foreign_pair_ignores_pyg_fixed_fee(self):
        """
        Verifica que en pares extranjeros directos (ej. EUR -> USD) o inversos (USD -> EUR)
        el fixed_fee configurado en PYG (ej. 5000 Gs) no se reste como si fuera USD/EUR.
        """
        self.comm_min.commission_percentage = Decimal('1.50')
        self.comm_min.fixed_fee = Decimal('5000.00')
        self.comm_min.save()

        now = timezone.now()
        ExchangeRate.objects.create(
            base_currency=self.eur,
            target_currency=self.usd,
            buy_rate=Decimal('1.0750'),
            sell_rate=Decimal('1.0950'),
            valid_from=now - timezone.timedelta(days=1),
            is_active=True,
        )

        # Directo EUR -> USD (mode=source) con 100 EUR
        resp_dir = self.client.get(reverse('kiosk:api_quote'), {
            'source_currency': 'EUR',
            'target_currency': 'USD',
            'amount': '100',
            'amount_mode': 'source',
        })
        self.assertEqual(resp_dir.status_code, 200)
        data_dir = resp_dir.json()
        self.assertTrue(data_dir['success'])
        self.assertFalse(data_dir['is_cross_rate'])
        # 100 * 1.075 = 107.50; 1.5% = 1.61; neto = 105.89 USD (sin restar 5000 USD)
        self.assertEqual(Decimal(data_dir['comision']), Decimal('1.61'))
        self.assertEqual(Decimal(data_dir['monto_destino']), Decimal('105.89'))

        # Inverso USD -> EUR (mode=target) pidiendo recibir 100 EUR
        resp_inv = self.client.get(reverse('kiosk:api_quote'), {
            'source_currency': 'USD',
            'target_currency': 'EUR',
            'amount': '100',
            'amount_mode': 'target',
        })
        self.assertEqual(resp_inv.status_code, 200)
        data_inv = resp_inv.json()
        self.assertTrue(data_inv['success'])
        self.assertFalse(data_inv['is_cross_rate'])
        # 100 * 1.095 = 109.50; +1.5% = 1.64; origen = 111.14 USD (sin sumar 5000 USD)
        self.assertEqual(Decimal(data_inv['comision']), Decimal('1.64'))
        self.assertEqual(Decimal(data_inv['monto_origen']), Decimal('111.14'))

