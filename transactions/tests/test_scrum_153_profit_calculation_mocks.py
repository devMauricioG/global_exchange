"""
SCRUM-153 — Pruebas unitarias con mocks: cálculo de ganancias (SCRUM-151).

Cubre ``TransactionAnalyticsService.compute_transaction_metrics`` (volumen, spread,
comisión, margen y canal), la normalización a PYG (``_resolve_pyg_factor`` y
``_build_rate_to_pyg_map``), los descuentos por segmento y ``parse_filters``.
Las transacciones y cotizaciones son objetos en memoria; el ORM está mockeado.
"""

from datetime import date, datetime, timezone as dt_timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase

from config.test_mocks import queryset_mock
from transactions.analytics import TransactionAnalyticsService as Analytics
from transactions.models import Transaction

ANALYTICS = 'transactions.analytics'
PYG = SimpleNamespace(id=1, code='PYG')
USD = SimpleNamespace(id=2, code='USD')
EUR = SimpleNamespace(id=3, code='EUR')
COMPRA = Transaction.TipoOperacion.COMPRA
VENTA = Transaction.TipoOperacion.VENTA


def rate(base, target, buy, sell):
    return SimpleNamespace(
        base_currency=base, target_currency=target,
        base_currency_id=base.id, target_currency_id=target.id,
        buy_rate=Decimal(buy), sell_rate=Decimal(sell),
    )


def make_tx(base=USD, target=PYG, tipo=COMPRA, origen='740000', destino='100', comision='1000',
            exchange_rate=None, segment='MIN', movements=(), pasarela='STRIPE'):
    cash_movements = MagicMock(name='cash_movements')
    cash_movements.all.return_value = list(movements)
    paid_at = datetime(2026, 12, 2, 15, 0, tzinfo=dt_timezone.utc)
    return SimpleNamespace(
        cliente=SimpleNamespace(segmentacion=segment),
        tipo_operacion=tipo,
        monto_origen=Decimal(origen),
        monto_destino=Decimal(destino),
        base_currency=base, target_currency=target,
        base_currency_id=base.id, target_currency_id=target.id,
        exchange_rate=exchange_rate,
        comision_segmento=Decimal(comision) if comision is not None else None,
        cash_movements=cash_movements,
        pasarela_pago=pasarela,
        effective_at=paid_at, fecha_pago=paid_at, created_at=paid_at,
    )


class ComputeTransactionMetricsTests(SimpleTestCase):
    """Ganancia por spread + comisión, normalizada a PYG, por transacción."""

    USD_PYG = rate(USD, PYG, '7300', '7400')

    def _metrics(self, tx, rate_map=None, pair_rates=None, discounts=None):
        return Analytics.compute_transaction_metrics(
            tx, rate_map or {'PYG': Decimal('1')}, pair_rates or {}, discounts or {},
        )

    def test_compra_usd_pyg_spread_commission_and_margin(self):
        m = self._metrics(make_tx(exchange_rate=self.USD_PYG))

        self.assertEqual(m['pair'], 'USD/PYG')
        self.assertEqual(m['base_amount'], Decimal('100'))
        self.assertEqual(m['volume_pyg'], Decimal('740000.00'))
        # spread 100 → margen unitario 50 → 100 USD × 50
        self.assertEqual(m['spread_gain_native'], Decimal('5000.00'))
        self.assertEqual(m['spread_gain_pyg'], Decimal('5000.00'))
        self.assertEqual(m['commission_pyg'], Decimal('1000.00'))
        self.assertEqual(m['total_profit_pyg'], Decimal('6000.00'))
        self.assertEqual(m['profit_margin_pct'], Decimal('0.81'))

    def test_venta_uses_monto_origen_as_base_amount(self):
        tx = make_tx(tipo=VENTA, origen='200', destino='1460000', exchange_rate=self.USD_PYG)
        m = self._metrics(tx)
        self.assertEqual(m['base_amount'], Decimal('200'))
        self.assertEqual(m['spread_gain_native'], Decimal('10000.00'))
        self.assertEqual(m['volume_pyg'], Decimal('1460000.00'))

    def test_segment_discount_reduces_spread_gain(self):
        m = self._metrics(make_tx(exchange_rate=self.USD_PYG, segment='VIP'), discounts={'VIP': Decimal('20')})
        self.assertEqual(m['spread_gain_native'], Decimal('4000.00'))
        self.assertEqual(m['segment_code'], 'VIP')

    def test_full_discount_leaves_only_commission(self):
        m = self._metrics(make_tx(exchange_rate=self.USD_PYG), discounts={'MIN': Decimal('100')})
        self.assertEqual(m['spread_gain_pyg'], Decimal('0.00'))
        self.assertEqual(m['total_profit_pyg'], Decimal('1000.00'))

    def test_missing_tx_rate_falls_back_to_latest_pair_rate(self):
        m = self._metrics(make_tx(), pair_rates={(USD.id, PYG.id): self.USD_PYG})
        self.assertEqual(m['spread_gain_native'], Decimal('5000.00'))

    def test_rate_for_other_pair_yields_no_spread_gain(self):
        m = self._metrics(make_tx(exchange_rate=rate(PYG, USD, '0.000135', '0.000137')))
        self.assertEqual(m['spread_gain_native'], Decimal('0'))
        self.assertEqual(m['total_profit_pyg'], Decimal('1000.00'))

    def test_inverted_spread_never_produces_negative_gain(self):
        m = self._metrics(make_tx(exchange_rate=rate(USD, PYG, '7400', '7300')))
        self.assertEqual(m['spread_gain_native'], Decimal('0'))

    def test_cross_pair_is_normalized_to_pyg_with_reference_rates(self):
        tx = make_tx(
            base=EUR, target=USD, tipo=VENTA, origen='100', destino='109', comision='0.50',
            exchange_rate=rate(EUR, USD, '1.08', '1.10'),
        )
        rate_map = {'PYG': Decimal('1'), 'USD': Decimal('7350'), 'EUR': Decimal('8000')}
        m = self._metrics(tx, rate_map=rate_map)

        self.assertEqual(m['volume_pyg'], Decimal('800000.00'))
        self.assertEqual(m['spread_gain_native'], Decimal('1.00'))
        self.assertEqual(m['spread_gain_pyg'], Decimal('7350.00'))
        self.assertEqual(m['commission_pyg'], Decimal('3675.00'))
        self.assertEqual(m['total_profit_pyg'], Decimal('11025.00'))
        self.assertEqual(m['profit_margin_pct'], Decimal('1.38'))

    def test_without_any_rate_volume_falls_back_to_monto_origen(self):
        tx = make_tx(base=EUR, target=USD, origen='50', destino='55', comision=None)
        m = self._metrics(tx)
        self.assertEqual(m['volume_pyg'], Decimal('50.00'))
        self.assertEqual(m['commission_native'], Decimal('0.00'))
        self.assertEqual(m['total_profit_pyg'], Decimal('0.00'))

    def test_zero_volume_does_not_divide_by_zero(self):
        m = self._metrics(make_tx(origen='0', destino='0', exchange_rate=self.USD_PYG))
        self.assertEqual(m['profit_margin_pct'], Decimal('0.00'))

    def test_cash_transaction_is_attributed_to_branch_register(self):
        register = SimpleNamespace(branch_name='Casa Matriz', register_code='CAJA-01', name='Caja 1')
        movement = SimpleNamespace(shift=SimpleNamespace(cash_register=register))
        m = self._metrics(make_tx(exchange_rate=self.USD_PYG, movements=[movement]))
        self.assertEqual(m['branch_key'], 'Casa Matriz')
        self.assertEqual(m['register_code'], 'CAJA-01')
        self.assertEqual(m['channel_label'], 'Casa Matriz (CAJA-01)')

    def test_transaction_without_cash_is_online_channel(self):
        m = self._metrics(make_tx(exchange_rate=self.USD_PYG, pasarela='STRIPE'))
        self.assertEqual(m['branch_key'], 'ONLINE')
        self.assertEqual(m['channel_label'], 'Canal Online (STRIPE)')


class PygFactorTests(SimpleTestCase):
    """Factor de conversión de una divisa a PYG."""

    def test_pyg_is_identity(self):
        self.assertEqual(Analytics._resolve_pyg_factor('pyg', None, {}), Decimal('1.000000'))

    def test_direct_rate_uses_mid_price(self):
        factor = Analytics._resolve_pyg_factor('USD', rate(USD, PYG, '7300', '7400'), {})
        self.assertEqual(factor, Decimal('7350.000000'))

    def test_inverse_rate_is_inverted(self):
        factor = Analytics._resolve_pyg_factor('USD', rate(PYG, USD, '0.0001', '0.0001'), {})
        self.assertEqual(factor, Decimal('10000.000000'))

    def test_unrelated_rate_uses_reference_map_or_zero(self):
        eur_usd = rate(EUR, USD, '1.08', '1.10')
        self.assertEqual(Analytics._resolve_pyg_factor('USD', eur_usd, {'USD': Decimal('7350')}), Decimal('7350'))
        self.assertEqual(Analytics._resolve_pyg_factor('BRL', eur_usd, {}), Decimal('0.00'))


class ReferenceRatesTests(SimpleTestCase):
    """Mapas de referencia construidos desde ``ExchangeRate`` y ``SegmentCommission`` (mockeados)."""

    @patch(f'{ANALYTICS}.ExchangeRate.objects')
    def test_rate_map_prefers_most_recent_and_inverts_pyg_base(self, rate_objects):
        brl = SimpleNamespace(id=4, code='BRL')
        to_pyg = [rate(USD, PYG, '7300', '7400'), rate(USD, PYG, '6900', '7100')]
        from_pyg = [rate(PYG, brl, '0.00068', '0.00072'), rate(PYG, USD, '0.0002', '0.0002')]

        def by_direction(**kwargs):
            return queryset_mock(to_pyg if 'target_currency__code' in kwargs else from_pyg)

        rate_objects.filter.side_effect = by_direction
        rate_map = Analytics._build_rate_to_pyg_map()

        self.assertEqual(rate_map['PYG'], Decimal('1.000000'))
        self.assertEqual(rate_map['USD'], Decimal('7350.000000'))
        self.assertEqual(rate_map['BRL'], Decimal('1428.571429'))

    @patch(f'{ANALYTICS}.SegmentCommission.objects')
    def test_segment_discount_map_defaults_missing_values_to_zero(self, commission_objects):
        commission_objects.filter.return_value = queryset_mock([
            SimpleNamespace(segment='VIP', spread_discount_percentage=Decimal('25')),
            SimpleNamespace(segment='COR', spread_discount_percentage=None),
        ])
        self.assertEqual(
            Analytics._build_segment_discount_map(),
            {'VIP': Decimal('25'), 'COR': Decimal('0.00')},
        )
        commission_objects.filter.assert_called_once_with(is_active=True)


@patch(f'{ANALYTICS}.timezone.localdate', return_value=date(2026, 12, 3))
class ParseFiltersTests(SimpleTestCase):
    """Normalización tolerante de los filtros del reporte de ganancias."""

    def test_defaults_to_completed_transactions_all_history(self, _today):
        f = Analytics.parse_filters(None)
        self.assertEqual(f['period'], 'all')
        self.assertEqual(f['estado'], Transaction.Estado.COMPLETADA)
        self.assertIsNone(f['parsed_desde'])

    def test_relative_period_is_resolved_from_today(self, _today):
        f = Analytics.parse_filters({'period': '7d'})
        self.assertEqual(f['parsed_desde'], date(2026, 11, 27))
        self.assertEqual(f['parsed_hasta'], date(2026, 12, 3))

    def test_explicit_dates_switch_to_custom_period(self, _today):
        f = Analytics.parse_filters({'period': '30d', 'fecha_desde': '2026-11-01'})
        self.assertEqual(f['period'], 'custom')
        self.assertEqual(f['parsed_desde'], date(2026, 11, 1))
        self.assertIsNone(f['parsed_hasta'])

    def test_invalid_values_are_discarded_without_errors(self, _today):
        f = Analytics.parse_filters({
            'period': '5y', 'segmento': 'XXX', 'tipo_operacion': 'otro',
            'estado': 'borrado', 'caja_id': 'abc', 'moneda': 'usd',
        })
        self.assertEqual(f['period'], 'all')
        self.assertEqual(f['segmento'], '')
        self.assertEqual(f['tipo_operacion'], '')
        self.assertEqual(f['estado'], Transaction.Estado.COMPLETADA)
        self.assertEqual(f['caja_id'], '')
        self.assertEqual(f['moneda'], 'USD')

    def test_all_states_and_online_channel_are_accepted(self, _today):
        f = Analytics.parse_filters({'estado': 'all', 'caja_id': 'ONLINE', 'segmento': 'vip'})
        self.assertEqual(f['estado'], 'ALL')
        self.assertEqual(f['caja_id'], 'ONLINE')
        self.assertEqual(f['segmento'], 'VIP')
