"""
SCRUM-153 — Pruebas unitarias con mocks: validación de caja en Kiosko (SCRUM-137).

Cubre la pre-validación de saldo y denominaciones del turno
(``TransactionService.check_cash_shift_availability``), la resolución del turno abierto
(``resolve_active_cash_shift``), el algoritmo de armado de cambio
(``_compute_denomination_breakdown``) y la validación de billetes del tótem
(``KioskCashService.validate_bills``). Sin base de datos (``SimpleTestCase``).
"""

from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock, PropertyMock, patch

from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import ValidationError
from django.test import SimpleTestCase

from apps.cash.models import CashRegister, CashShift, ShiftStatus
from apps.cash.services import CashShiftError, InsufficientCashBalanceError
from config.test_mocks import fake_currency, queryset_mock
from transactions.kiosk_cash_service import InvalidBillDenominationError, KioskCashService
from transactions.services import TransactionService

INVENTORY = 'apps.cash.inventory_models.BanknoteInventory.objects'
DENOMINATIONS = 'apps.cash.inventory_models.CurrencyDenomination.objects'


def make_shift(balance='1000', breakdown=None):
    shift = MagicMock(name='CashShift', shift_number='SHIFT-20261203-KIOSK01-0001')
    shift.cash_register = SimpleNamespace(register_code='KIOSK-01')
    shift.calculate_current_balance.return_value = Decimal(balance)
    shift.denominations_breakdown_json = breakdown or {}
    return shift


def inventory_row(value, quantity, pk):
    return SimpleNamespace(denomination=SimpleNamespace(id=pk, value=Decimal(value)), quantity=quantity)


class CheckCashShiftAvailabilityTests(SimpleTestCase):
    """Pre-validación de saldo y billetes antes de dispensar efectivo desde el Kiosko."""

    def setUp(self):
        self.usd = fake_currency('USD', 2)
        patches = [
            patch.object(TransactionService, '_resolve_currency_obj', side_effect=self._currency),
            patch(INVENTORY),
            patch(DENOMINATIONS),
        ]
        _, self.inventory, self.denoms = [p.start() for p in patches]
        for p in patches:
            self.addCleanup(p.stop)
        self.inventory.filter.return_value = queryset_mock([])
        self.denoms.filter.return_value = queryset_mock([])

    def _currency(self, value):
        return value if not isinstance(value, str) else fake_currency(value.upper())

    def _check(self, shift, amount, **kwargs):
        with patch.object(TransactionService, 'resolve_active_cash_shift', return_value=shift) as resolver:
            result = TransactionService.check_cash_shift_availability(
                currency_out=self.usd, amount_out=amount, prefer_kiosk=True, **kwargs,
            )
        resolver.assert_called_once_with(shift=None, cashier=None, prefer_kiosk=True)
        return result

    def test_non_positive_amount_is_rejected(self):
        with self.assertRaises(ValidationError):
            self._check(make_shift(), '0')

    def test_insufficient_shift_balance_blocks_before_checking_bills(self):
        with self.assertRaisesMessage(InsufficientCashBalanceError, 'Saldo insuficiente'):
            self._check(make_shift(balance='99.99'), '100')
        self.inventory.filter.assert_not_called()

    def test_without_inventory_or_breakdown_only_balance_is_checked(self):
        result = self._check(make_shift(balance='500'), '120')
        self.assertTrue(result['available'])
        self.assertFalse(result['inventory_tracked'])
        self.assertEqual(result['available_balance'], Decimal('500'))
        self.assertEqual(result['resulting_balance'], Decimal('380'))
        self.assertEqual(result['denominations_out_by_value'], {})

    def test_register_inventory_builds_dispense_plan(self):
        self.inventory.filter.return_value = queryset_mock([
            inventory_row('100', 3, pk=11),
            inventory_row('50', 2, pk=12),
            inventory_row('20', 10, pk=13),
        ])
        result = self._check(make_shift(), '270')

        self.assertTrue(result['inventory_tracked'])
        self.assertEqual(result['denominations_out_by_value'], {'100': 2, '50': 1, '20': 1})
        self.assertEqual(result['denominations_out_by_id'], {11: 2, 12: 1, 13: 1})
        filter_kwargs = self.inventory.filter.call_args.kwargs
        self.assertIs(filter_kwargs['currency'], self.usd)

    def test_register_inventory_without_exact_change_is_rejected(self):
        self.inventory.filter.return_value = queryset_mock([inventory_row('100', 5, pk=11)])
        with self.assertRaisesMessage(InsufficientCashBalanceError, 'Denominaciones físicas insuficientes'):
            self._check(make_shift(), '50')

    def test_requested_bills_above_stock_are_rejected(self):
        self.inventory.filter.return_value = queryset_mock([inventory_row('100', 1, pk=11)])
        with self.assertRaisesMessage(InsufficientCashBalanceError, 'solicitado=2, disponible=1'):
            self._check(make_shift(), '200', denominations_out={'100': 2})

    def test_cents_are_ignored_when_register_holds_only_whole_bills(self):
        self.inventory.filter.return_value = queryset_mock([inventory_row('100', 3, pk=11)])
        result = self._check(make_shift(), '200.75')
        self.assertEqual(result['denominations_out_by_value'], {'100': 2})
        self.assertEqual(result['amount_out'], Decimal('200.75'))

    def test_shift_json_breakdown_is_used_when_register_has_no_inventory(self):
        shift = make_shift(breakdown={'USD': {'100': 1, '20': 5, '5': 0}})
        result = self._check(shift, '140')
        self.assertFalse(result['inventory_tracked'])
        self.assertEqual(result['denominations_out_by_value'], {'100': 1, '20': 2})

    def test_shift_json_breakdown_without_combination_is_rejected(self):
        shift = make_shift(breakdown={'USD': {'100': 2}})
        with self.assertRaisesMessage(InsufficientCashBalanceError, 'no permiten'):
            self._check(shift, '150')

    def test_incoming_bills_are_normalized_by_value(self):
        result = self._check(
            make_shift(), '10', currency_in='PYG', denominations_in={'100000': 2, '50000': 0},
        )
        self.assertEqual(result['denominations_in_by_value'], {'100000': 2})


class ComputeDenominationBreakdownTests(SimpleTestCase):
    """Algoritmo voraz + backtracking para armar el cambio exacto con el stock disponible."""

    compute = staticmethod(TransactionService._compute_denomination_breakdown)

    def test_greedy_plan_uses_largest_bills_first(self):
        stock = {Decimal('100'): 5, Decimal('50'): 5, Decimal('10'): 5}
        self.assertEqual(self.compute(stock, Decimal('260')), {Decimal('100'): 2, Decimal('50'): 1, Decimal('10'): 1})

    def test_backtracking_finds_plan_when_greedy_fails(self):
        stock = {Decimal('50'): 1, Decimal('20'): 3}
        self.assertEqual(self.compute(stock, Decimal('60')), {Decimal('20'): 3})

    def test_respects_available_quantities(self):
        stock = {Decimal('100'): 1, Decimal('20'): 10}
        self.assertEqual(self.compute(stock, Decimal('300')), {Decimal('100'): 1, Decimal('20'): 10})

    def test_returns_none_when_total_stock_is_short(self):
        self.assertIsNone(self.compute({Decimal('100'): 2}, Decimal('300')))

    def test_coins_are_handled_in_cents(self):
        stock = {Decimal('1'): 2, Decimal('0.25'): 4}
        self.assertEqual(self.compute(stock, Decimal('2.75')), {Decimal('1'): 2, Decimal('0.25'): 3})

    def test_zero_target_needs_no_bills_and_negative_is_invalid(self):
        self.assertEqual(self.compute({Decimal('10'): 1}, Decimal('0')), {})
        self.assertIsNone(self.compute({Decimal('10'): 1}, Decimal('-10')))

    def test_empty_stock_returns_none(self):
        self.assertIsNone(self.compute({Decimal('10'): 0}, Decimal('10')))


class ResolveActiveCashShiftTests(SimpleTestCase):
    """Resolución del turno abierto que respalda la operación del Kiosko."""

    def _open_qs(self, objects, general=None, kiosk=None, by_cashier=None):
        open_qs = MagicMock(name='OpenShifts')
        open_qs.first.return_value = general

        def narrowed(*args, **kwargs):
            if 'cashier' in kwargs:
                return queryset_mock([by_cashier] if by_cashier else [])
            return queryset_mock([kiosk] if kiosk else [])

        open_qs.filter.side_effect = narrowed
        objects.filter.return_value.select_related.return_value = open_qs
        return open_qs

    def test_closed_shift_instance_is_rejected(self):
        shift = CashShift(shift_number='SHIFT-CERRADO', status=ShiftStatus.RECONCILED)
        with self.assertRaisesMessage(CashShiftError, 'no se encuentra abierto'):
            TransactionService.resolve_active_cash_shift(shift=shift)

    def test_open_shift_instance_is_returned_as_is(self):
        shift = CashShift(shift_number='SHIFT-OK', status=ShiftStatus.OPEN)
        self.assertIs(TransactionService.resolve_active_cash_shift(shift=shift), shift)

    def test_register_without_current_shift_is_rejected(self):
        register = CashRegister(register_code='KIOSK-01')
        with patch.object(CashRegister, 'current_shift', new_callable=PropertyMock, return_value=None):
            with self.assertRaisesMessage(CashShiftError, 'KIOSK-01 no cuenta con un turno abierto'):
                TransactionService.resolve_active_cash_shift(shift=register)

    @patch('apps.cash.models.CashRegister.objects')
    @patch('apps.cash.models.CashShift.objects')
    def test_unknown_identifier_is_rejected(self, shift_objects, register_objects):
        shift_objects.filter.return_value = queryset_mock([])
        register_objects.filter.return_value = queryset_mock([])
        with self.assertRaisesMessage(CashShiftError, "identificador '999'"):
            TransactionService.resolve_active_cash_shift(shift='999')

    @patch('apps.cash.models.CashShift.objects')
    def test_prefer_kiosk_picks_kiosk_shift_over_general_one(self, shift_objects):
        kiosk = SimpleNamespace(is_open=True, shift_number='KIOSK')
        general = SimpleNamespace(is_open=True, shift_number='GENERAL')
        self._open_qs(shift_objects, general=general, kiosk=kiosk)

        result = TransactionService.resolve_active_cash_shift(cashier=AnonymousUser(), prefer_kiosk=True)

        self.assertIs(result, kiosk)
        shift_objects.filter.assert_called_once_with(status=ShiftStatus.OPEN)

    @patch('apps.cash.models.CashShift.objects')
    def test_authenticated_cashier_uses_own_shift(self, shift_objects):
        own = SimpleNamespace(is_open=True, shift_number='PROPIO')
        self._open_qs(shift_objects, general=SimpleNamespace(is_open=True), by_cashier=own)
        cashier = SimpleNamespace(is_authenticated=True)
        self.assertIs(TransactionService.resolve_active_cash_shift(cashier=cashier, prefer_kiosk=True), own)

    @patch('apps.cash.models.CashShift.objects')
    def test_no_open_shift_blocks_cash_operation(self, shift_objects):
        self._open_qs(shift_objects)
        with self.assertRaisesMessage(CashShiftError, 'No existe un turno de caja abierto'):
            TransactionService.resolve_active_cash_shift(prefer_kiosk=True)


class ValidateBillsTests(SimpleTestCase):
    """Validador de billetes aceptados por el tótem (sin hardware ni BD)."""

    def test_list_of_bills_is_totalized(self):
        total, breakdown = KioskCashService.validate_bills('usd', [100, 100, 20, Decimal('5')])
        self.assertEqual(total, Decimal('225'))
        self.assertEqual(breakdown, {100: 2, 20: 1, 5: 1})

    def test_dict_of_bills_skips_zero_quantities(self):
        total, breakdown = KioskCashService.validate_bills('PYG', {'100000': 3, 50000: 0})
        self.assertEqual(total, Decimal('300000'))
        self.assertEqual(breakdown, {100000: 3})

    def test_denomination_not_in_series_is_rejected(self):
        with self.assertRaisesMessage(InvalidBillDenominationError, 'no permitida'):
            KioskCashService.validate_bills('USD', [100, 3])

    def test_currency_not_enabled_for_totem_is_rejected(self):
        with self.assertRaisesMessage(InvalidBillDenominationError, 'no habilitada'):
            KioskCashService.validate_bills('JPY', [1000])

    def test_empty_or_malformed_input_is_rejected(self):
        with self.assertRaises(InvalidBillDenominationError):
            KioskCashService.validate_bills('USD', {100: 0})
        with self.assertRaises(InvalidBillDenominationError):
            KioskCashService.validate_bills('USD', ['abc'])
        with self.assertRaises(InvalidBillDenominationError):
            KioskCashService.validate_bills('USD', '100')
