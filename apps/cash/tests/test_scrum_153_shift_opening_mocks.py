"""
SCRUM-153 — Pruebas unitarias con mocks: apertura de turnos con ajustes (SCRUM-139).

Ejercita ``CashService.open_shift``, ``get_previous_shift_final_balances`` y
``_detect_and_create_opening_adjustments`` reemplazando el ORM por mocks. Las clases
heredan de ``SimpleTestCase``: cualquier acceso real a la base de datos hace fallar el test.
"""

from datetime import datetime, timezone as dt_timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import ANY, MagicMock, call, patch

from django.test import SimpleTestCase

from apps.cash.models import (
    AjusteMotivo,
    CashRegisterStatus,
    MovementFlow,
    MovementType,
    ShiftStatus,
)
from apps.cash.services import CashRegisterError, CashService, CashShiftError
from config.test_mocks import NoDbAtomicMixin, fake_currency, queryset_mock
from rates.models import Currency

FIXED_NOW = datetime(2026, 12, 3, 9, 30, tzinfo=dt_timezone.utc)
SERVICES = 'apps.cash.services'


def make_register(**overrides):
    """Caja física mockeada, habilitada y cerrada por defecto."""
    register = MagicMock(name='CashRegister')
    register.is_active = overrides.get('is_active', True)
    register.is_open = overrides.get('is_open', False)
    register.register_code = overrides.get('register_code', 'CAJA-01')
    register.current_shift = overrides.get('current_shift')
    return register


def make_cashier(username='cajero1'):
    return SimpleNamespace(pk=10, username=username, is_authenticated=True)


class OpenShiftGuardsTests(NoDbAtomicMixin, SimpleTestCase):
    """Reglas de bloqueo previas a la apertura (RN05)."""

    def test_disabled_register_is_rejected(self):
        register = make_register(is_active=False)
        with patch(f'{SERVICES}.CashShift') as shift_cls:
            with self.assertRaisesMessage(CashRegisterError, 'deshabilitada'):
                CashService.open_shift(register, make_cashier(), {'PYG': 1000})
        shift_cls.objects.create.assert_not_called()

    def test_already_open_register_reports_current_shift(self):
        register = make_register(
            is_open=True,
            current_shift=SimpleNamespace(shift_number='SHIFT-20261203-CAJA01-0001'),
        )
        with patch(f'{SERVICES}.CashShift') as shift_cls:
            with self.assertRaisesMessage(CashRegisterError, 'SHIFT-20261203-CAJA01-0001'):
                CashService.open_shift(register, make_cashier(), {'PYG': 1000})
        shift_cls.objects.create.assert_not_called()

    def test_cashier_with_another_open_shift_is_rejected(self):
        existing = SimpleNamespace(
            shift_number='SHIFT-20261203-CAJA02-0001',
            cash_register=SimpleNamespace(register_code='CAJA-02'),
        )
        with patch(f'{SERVICES}.CashShift') as shift_cls:
            shift_cls.objects.filter.return_value = queryset_mock([existing])
            with self.assertRaisesMessage(CashShiftError, 'CAJA-02'):
                CashService.open_shift(make_register(), make_cashier(), {'PYG': 1000})
            shift_cls.objects.filter.assert_called_once_with(cashier=ANY, status=ShiftStatus.OPEN)
        shift_cls.objects.create.assert_not_called()

    def test_negative_initial_float_is_rejected(self):
        with patch(f'{SERVICES}.CashShift') as shift_cls:
            shift_cls.objects.filter.return_value = queryset_mock([])
            with self.assertRaisesMessage(CashShiftError, 'no puede ser negativo'):
                CashService.open_shift(make_register(), make_cashier(), {'USD': '-5'})
        shift_cls.objects.create.assert_not_called()


@patch(f'{SERVICES}.timezone.now', return_value=FIXED_NOW)
@patch(f'{SERVICES}.Currency')
@patch(f'{SERVICES}.CashMovement')
@patch(f'{SERVICES}.CashShift')
class OpenShiftHappyPathTests(NoDbAtomicMixin, SimpleTestCase):
    """Creación del turno, movimientos de fondo inicial y actualización de la caja."""

    def _open(self, shift_cls, initial, shifts_today=0, **kwargs):
        qs = queryset_mock([None] * shifts_today)
        qs.exists.return_value = False  # el cajero no tiene otro turno abierto
        shift_cls.objects.filter.return_value = qs
        shift_cls.objects.create.side_effect = lambda **kw: SimpleNamespace(**kw)
        self.register = make_register()
        self.cashier = make_cashier()
        with patch.object(
            CashService, '_detect_and_create_opening_adjustments', return_value=[],
        ) as detect:
            shift = CashService.open_shift(self.register, self.cashier, initial, **kwargs)
        self.detect = detect
        return shift

    def test_shift_number_is_sequential_per_register_and_day(self, shift_cls, movement_cls, currency_cls, _now):
        shift = self._open(shift_cls, {'PYG': 1000}, shifts_today=2)
        self.assertEqual(shift.shift_number, 'SHIFT-20261203-CAJA01-0003')
        self.assertEqual(shift.status, ShiftStatus.OPEN)
        self.assertEqual(shift.opened_at, FIXED_NOW)

    def test_initial_balances_are_normalized_to_four_decimals_and_upper_code(
        self, shift_cls, movement_cls, currency_cls, _now,
    ):
        shift = self._open(shift_cls, {'pyg': 1500000, 'usd': Decimal('250.5')})
        self.assertEqual(
            shift.initial_balances_json,
            {'PYG': '1500000.0000', 'USD': '250.5000'},
        )

    def test_initial_float_movement_only_for_positive_amounts(self, shift_cls, movement_cls, currency_cls, _now):
        usd = fake_currency('USD', 2)
        currency_cls.objects.get.return_value = usd
        self._open(shift_cls, {'USD': 300, 'EUR': 0}, keycloak_user_id='kc-123')

        currency_cls.objects.get.assert_called_once_with(code='USD')
        movement_cls.objects.create.assert_called_once()
        kwargs = movement_cls.objects.create.call_args.kwargs
        self.assertEqual(kwargs['movement_type'], MovementType.INITIAL_FLOAT)
        self.assertEqual(kwargs['flow'], MovementFlow.IN)
        self.assertIs(kwargs['currency'], usd)
        self.assertEqual(kwargs['amount'], Decimal('300.0000'))
        self.assertEqual(kwargs['previous_balance'], Decimal('0.0000'))
        self.assertEqual(kwargs['resulting_balance'], Decimal('300.0000'))
        self.assertEqual(kwargs['keycloak_user_id'], 'kc-123')
        self.assertEqual(kwargs['receipt_number'], 'REC-INIT-SHIFT-20261203-CAJA01-0001-USD')

    def test_adjustment_detection_receives_normalized_balances_and_reason(
        self, shift_cls, movement_cls, currency_cls, _now,
    ):
        shift = self._open(
            shift_cls, {'PYG': 1000}, adjustment_reason='Conteo previo erróneo', keycloak_user_id='kc-1',
        )
        self.detect.assert_called_once_with(
            shift=shift,
            cash_register=self.register,
            normalized_initial={'PYG': '1000.0000'},
            cashier=self.cashier,
            keycloak_user_id='kc-1',
            adjustment_reason='Conteo previo erróneo',
        )

    def test_register_is_marked_open_with_current_cashier(self, shift_cls, movement_cls, currency_cls, _now):
        self._open(shift_cls, {'PYG': 1000})
        self.assertEqual(self.register.status, CashRegisterStatus.OPEN)
        self.assertIs(self.register.current_cashier, self.cashier)
        self.assertEqual(self.register.initial_balances_json, {'PYG': '1000.0000'})
        self.assertEqual(self.register.opened_at, FIXED_NOW)
        self.register.save.assert_called_once_with(
            update_fields=['status', 'current_cashier', 'initial_balances_json', 'opened_at', 'updated_at'],
        )


class PreviousShiftBalancesTests(SimpleTestCase):
    """``get_previous_shift_final_balances`` con el manager de ``CashShift`` mockeado."""

    @patch(f'{SERVICES}.CashShift')
    def test_without_previous_shift_returns_empty(self, shift_cls):
        shift_cls.objects.filter.return_value = queryset_mock([])
        previous, balances = CashService.get_previous_shift_final_balances(make_register())
        self.assertIsNone(previous)
        self.assertEqual(balances, {})

    @patch(f'{SERVICES}.CashShift')
    def test_final_balances_are_decimals_with_upper_codes(self, shift_cls):
        prev = SimpleNamespace(final_balances_json={'pyg': '500000.0000', 'USD': 120})
        shift_cls.objects.filter.return_value = queryset_mock([prev])
        register = make_register()

        previous, balances = CashService.get_previous_shift_final_balances(register)

        self.assertIs(previous, prev)
        self.assertEqual(balances, {'PYG': Decimal('500000.0000'), 'USD': Decimal('120')})
        filter_kwargs = shift_cls.objects.filter.call_args.kwargs
        self.assertIs(filter_kwargs['cash_register'], register)
        self.assertEqual(
            filter_kwargs['status__in'],
            [ShiftStatus.CLOSED, ShiftStatus.RECONCILED, ShiftStatus.DISCREPANCY],
        )
        shift_cls.objects.filter.return_value.order_by.assert_called_once_with('-closed_at', '-id')


@patch(f'{SERVICES}.AjusteCaja')
@patch(f'{SERVICES}.Currency.objects')
class OpeningAdjustmentsTests(SimpleTestCase):
    """Detección de descuadres contra el turno previo (SCRUM-139)."""

    def setUp(self):
        self.shift = SimpleNamespace(shift_number='SHIFT-20261203-CAJA01-0002')
        self.previous = SimpleNamespace(shift_number='SHIFT-20261202-CAJA01-0001')
        self.cashier = make_cashier()
        self.currencies = {'PYG': fake_currency('PYG', 1), 'USD': fake_currency('USD', 2)}

    def _detect(self, previous_finals, declared, reason='', previous=True):
        with patch.object(
            CashService,
            'get_previous_shift_final_balances',
            return_value=(self.previous if previous else None, previous_finals),
        ):
            return CashService._detect_and_create_opening_adjustments(
                shift=self.shift,
                cash_register=make_register(),
                normalized_initial=declared,
                cashier=self.cashier,
                keycloak_user_id='kc-9',
                adjustment_reason=reason,
            )

    def _wire_currencies(self, currency_objects):
        currency_objects.get.side_effect = lambda code: self.currencies[code]

    def test_first_shift_of_register_creates_no_adjustments(self, currency_objects, ajuste_cls):
        result = self._detect({}, {'PYG': '1000.0000'}, previous=False)
        self.assertEqual(result, [])
        ajuste_cls.assert_not_called()

    def test_matching_balances_create_no_adjustments(self, currency_objects, ajuste_cls):
        self._wire_currencies(currency_objects)
        result = self._detect({'PYG': Decimal('1000')}, {'PYG': '1000.0000'})
        self.assertEqual(result, [])
        ajuste_cls.assert_not_called()

    def test_surplus_creates_sobrante_adjustment(self, currency_objects, ajuste_cls):
        self._wire_currencies(currency_objects)
        result = self._detect({'PYG': Decimal('1000')}, {'PYG': '1500.0000'})

        self.assertEqual(len(result), 1)
        kwargs = ajuste_cls.call_args.kwargs
        self.assertEqual(kwargs['motivo'], AjusteMotivo.SOBRANTE_PREVIO)
        self.assertEqual(kwargs['difference'], Decimal('500.0000'))
        self.assertEqual(kwargs['previous_final_balance'], Decimal('1000'))
        self.assertEqual(kwargs['declared_initial_balance'], Decimal('1500.0000'))
        self.assertIs(kwargs['previous_shift'], self.previous)
        self.assertIs(kwargs['currency'], self.currencies['PYG'])
        self.assertEqual(kwargs['keycloak_user_id'], 'kc-9')
        self.assertIn(self.shift.shift_number, kwargs['motivo_detalle'])
        ajuste_cls.return_value.save.assert_called_once_with()

    def test_shortage_creates_faltante_adjustment_with_manual_reason(self, currency_objects, ajuste_cls):
        self._wire_currencies(currency_objects)
        self._detect({'USD': Decimal('200')}, {'USD': '150.0000'}, reason='Billete dañado retirado')

        kwargs = ajuste_cls.call_args.kwargs
        self.assertEqual(kwargs['motivo'], AjusteMotivo.FALTANTE_PREVIO)
        self.assertEqual(kwargs['difference'], Decimal('-50.0000'))
        self.assertEqual(kwargs['motivo_detalle'], 'Billete dañado retirado')

    def test_currency_missing_in_declaration_counts_as_full_shortage(self, currency_objects, ajuste_cls):
        self._wire_currencies(currency_objects)
        self._detect(
            {'PYG': Decimal('1000'), 'USD': Decimal('80')},
            {'PYG': '1000.0000'},
        )
        ajuste_cls.assert_called_once()
        kwargs = ajuste_cls.call_args.kwargs
        self.assertIs(kwargs['currency'], self.currencies['USD'])
        self.assertEqual(kwargs['difference'], Decimal('-80.0000'))
        self.assertEqual(kwargs['motivo'], AjusteMotivo.FALTANTE_PREVIO)

    def test_adjustments_are_created_in_currency_code_order(self, currency_objects, ajuste_cls):
        self._wire_currencies(currency_objects)
        self._detect(
            {'USD': Decimal('10'), 'PYG': Decimal('10')},
            {'USD': '20.0000', 'PYG': '5.0000'},
        )
        self.assertEqual(
            currency_objects.get.call_args_list,
            [call(code='PYG'), call(code='USD')],
        )

    def test_unknown_currency_is_skipped_and_logged(self, currency_objects, ajuste_cls):
        def get_currency(code):
            if code == 'XXX':
                raise Currency.DoesNotExist
            return self.currencies[code]

        currency_objects.get.side_effect = get_currency
        with self.assertLogs(SERVICES, level='WARNING') as logs:
            result = self._detect(
                {'XXX': Decimal('5'), 'PYG': Decimal('100')},
                {'PYG': '90.0000'},
            )
        self.assertEqual(len(result), 1)
        self.assertIs(ajuste_cls.call_args.kwargs['currency'], self.currencies['PYG'])
        self.assertTrue(any('XXX' in line for line in logs.output))
