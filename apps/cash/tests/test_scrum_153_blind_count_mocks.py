"""
SCRUM-153 — Pruebas unitarias con mocks: arqueo manual / ciego y cierre de turno (SCRUM-140).

Cubre ``CashShift.close_and_reconcile``, ``CashShift.calculate_current_balance``,
``CashService.close_shift``, ``CashService.totalize_denomination_count`` y
``CashService.register_movement`` sin tocar la base de datos (``SimpleTestCase``).
"""

from datetime import datetime, timezone as dt_timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import SimpleTestCase

from apps.cash.models import (
    CashRegister,
    CashRegisterStatus,
    CashShift,
    MovementFlow,
    MovementType,
    ShiftStatus,
)
from apps.cash.services import CashService, CashShiftError, InsufficientCashBalanceError
from config.test_mocks import NoDbAtomicMixin, fake_currency, queryset_mock

FIXED_NOW = datetime(2026, 12, 3, 18, 0, tzinfo=dt_timezone.utc)
SERVICES = 'apps.cash.services'
User = get_user_model()


def build_open_shift(initial=None, status=ShiftStatus.OPEN):
    """Turno en memoria (sin guardar) asociado a una caja también en memoria."""
    register = CashRegister(register_code='CAJA-01', name='Caja 1', status=CashRegisterStatus.OPEN)
    return CashShift(
        shift_number='SHIFT-20261203-CAJA01-0001',
        status=status,
        cash_register=register,
        initial_balances_json=initial or {},
        denominations_breakdown_json={'PYG': {'100000': 5}},
    )


@patch('apps.cash.models.timezone.now', return_value=FIXED_NOW)
@patch.object(CashRegister, 'save')
@patch.object(CashShift, 'save')
class CloseAndReconcileTests(SimpleTestCase):
    """Cálculo de diferencias del arqueo ciego contra el saldo teórico."""

    def setUp(self):
        self.supervisor = User(username='tesorero')
        self.shift = build_open_shift()

    def _close(self, expected, counted, **kwargs):
        with patch.object(CashShift, 'calculate_expected_balances', return_value=expected):
            self.shift.close_and_reconcile(counted, closed_by=self.supervisor, **kwargs)

    def test_exact_count_marks_shift_reconciled(self, shift_save, register_save, _now):
        self._close({'PYG': '1500000.0000', 'USD': '200.0000'}, {'PYG': 1500000, 'USD': '200'})

        self.assertEqual(self.shift.status, ShiftStatus.RECONCILED)
        self.assertEqual(self.shift.difference_balances_json, {'PYG': '0.0000', 'USD': '0.0000'})
        self.assertEqual(self.shift.final_balances_json, {'PYG': '1500000.0000', 'USD': '200.0000'})
        self.assertEqual(self.shift.closed_at, FIXED_NOW)
        self.assertIs(self.shift.closed_by, self.supervisor)
        shift_save.assert_called_once_with()

    def test_shortage_and_surplus_mark_discrepancy(self, shift_save, register_save, _now):
        self._close({'PYG': '1000000.0000', 'USD': '100.0000'}, {'PYG': '950000', 'USD': '105'})

        self.assertEqual(self.shift.status, ShiftStatus.DISCREPANCY)
        self.assertEqual(
            self.shift.difference_balances_json,
            {'PYG': '-50000.0000', 'USD': '5.0000'},
        )
        self.assertEqual(self.shift.expected_balances_json, {'PYG': '1000000.0000', 'USD': '100.0000'})

    def test_currency_not_counted_is_treated_as_zero(self, shift_save, register_save, _now):
        self._close({'PYG': '1000.0000', 'EUR': '50.0000'}, {'PYG': '1000'})
        self.assertEqual(self.shift.final_balances_json['EUR'], '0.0000')
        self.assertEqual(self.shift.difference_balances_json['EUR'], '-50.0000')
        self.assertEqual(self.shift.status, ShiftStatus.DISCREPANCY)

    def test_unexpected_currency_in_count_is_a_surplus(self, shift_save, register_save, _now):
        self._close({'PYG': '1000.0000'}, {'PYG': '1000', 'brl': '20'})
        self.assertEqual(self.shift.difference_balances_json['BRL'], '20.0000')
        self.assertEqual(self.shift.status, ShiftStatus.DISCREPANCY)

    def test_register_is_closed_and_released(self, shift_save, register_save, _now):
        register = self.shift.cash_register
        self._close({'PYG': '1000.0000'}, {'PYG': '1000'}, closing_notes='Sin novedades')

        self.assertEqual(register.status, CashRegisterStatus.CLOSED)
        self.assertIsNone(register.current_cashier_id)
        self.assertEqual(register.final_balances_json, {'PYG': '1000.0000'})
        self.assertEqual(register.closed_at, FIXED_NOW)
        self.assertEqual(self.shift.closing_notes, 'Sin novedades')
        register_save.assert_called_once_with(
            update_fields=['status', 'current_cashier', 'final_balances_json', 'closed_at', 'updated_at'],
        )

    def test_opening_breakdown_kept_unless_new_breakdown_given(self, shift_save, register_save, _now):
        self._close({'PYG': '1000.0000'}, {'PYG': '1000'})
        self.assertEqual(self.shift.denominations_breakdown_json, {'PYG': {'100000': 5}})

    def test_already_closed_shift_cannot_be_reconciled_again(self, shift_save, register_save, _now):
        self.shift.status = ShiftStatus.RECONCILED
        with self.assertRaisesMessage(ValidationError, 'ya se encuentra cerrado'):
            self._close({'PYG': '1000.0000'}, {'PYG': '1000'})
        shift_save.assert_not_called()
        register_save.assert_not_called()


class CurrentBalanceTests(SimpleTestCase):
    """Saldo teórico en vivo: inicial + ingresos − egresos (sin contar el fondo inicial dos veces)."""

    def test_balance_combines_initial_float_and_movements(self):
        shift = build_open_shift(initial={'USD': '1000.0000'})
        movements = queryset_mock([
            SimpleNamespace(flow=MovementFlow.IN, amount=Decimal('500')),
            SimpleNamespace(flow=MovementFlow.OUT, amount=Decimal('200')),
            SimpleNamespace(flow=MovementFlow.IN, amount=Decimal('25.50')),
        ])
        with patch.object(CashShift, 'movements', movements):
            balance = shift.calculate_current_balance('usd')

        self.assertEqual(balance, Decimal('1325.50'))
        movements.filter.assert_called_once_with(currency__code='USD')
        movements.exclude.assert_called_once_with(movement_type=MovementType.INITIAL_FLOAT)

    def test_currency_without_float_or_movements_is_zero(self):
        shift = build_open_shift(initial={'PYG': '5000.0000'})
        with patch.object(CashShift, 'movements', queryset_mock([])):
            self.assertEqual(shift.calculate_current_balance('EUR'), Decimal('0.0000'))


@patch(f'{SERVICES}.CashShift')
class CloseShiftServiceTests(NoDbAtomicMixin, SimpleTestCase):
    """``CashService.close_shift`` bloquea la fila y delega el arqueo en el modelo."""

    def _locked(self, shift_cls, is_open=True):
        locked = MagicMock(name='LockedShift', is_open=is_open, closing_denominations_json={})
        shift_cls.objects.select_for_update.return_value.get.return_value = locked
        return locked

    def test_blind_count_denominations_saved_and_reconcile_delegated(self, shift_cls):
        locked = self._locked(shift_cls)
        shift = MagicMock(pk=7)
        breakdown = {'USD': [{'value': '100.00', 'quantity': 2, 'subtotal': '200.00'}]}
        supervisor = SimpleNamespace(username='tesorero')

        result = CashService.close_shift(
            shift, {'USD': '200'}, closed_by=supervisor,
            closing_notes='Arqueo ciego', closing_denominations=breakdown,
        )

        shift_cls.objects.select_for_update.return_value.get.assert_called_once_with(pk=7)
        self.assertEqual(locked.closing_denominations_json, breakdown)
        locked.close_and_reconcile.assert_called_once_with(
            counted_balances={'USD': '200'},
            closed_by=supervisor,
            closing_notes='Arqueo ciego',
            denominations_breakdown=None,
        )
        shift.refresh_from_db.assert_called_once_with()
        self.assertIs(result, shift)

    def test_denominations_not_written_on_already_closed_shift(self, shift_cls):
        locked = self._locked(shift_cls, is_open=False)
        locked.close_and_reconcile.side_effect = ValidationError('Este turno ya se encuentra cerrado o arqueado.')
        shift = MagicMock(pk=7)

        with self.assertRaises(ValidationError):
            CashService.close_shift(
                shift, {'USD': '1'}, closed_by=None, closing_denominations={'USD': [{'value': '1.00'}]},
            )
        self.assertEqual(locked.closing_denominations_json, {})
        shift.refresh_from_db.assert_not_called()


@patch('apps.cash.inventory_models.CurrencyDenomination.objects')
class TotalizeDenominationCountTests(SimpleTestCase):
    """Conversión del conteo de billetes ``{id: cantidad}`` en totales y desglose por divisa."""

    def setUp(self):
        usd, pyg = fake_currency('USD', 2), fake_currency('PYG', 1)
        self.denoms = [
            SimpleNamespace(pk=1, value=Decimal('100000'), is_coin=False, currency=pyg),
            SimpleNamespace(pk=2, value=Decimal('100'), is_coin=False, currency=usd),
            SimpleNamespace(pk=3, value=Decimal('0.25'), is_coin=True, currency=usd),
        ]

    def test_totals_and_breakdown_per_currency(self, denom_objects):
        denom_objects.filter.return_value = queryset_mock(self.denoms)

        totals, breakdown = CashService.totalize_denomination_count({1: 3, 2: 4, 3: 2})

        self.assertEqual(totals, {'PYG': Decimal('300000'), 'USD': Decimal('400.50')})
        self.assertEqual(breakdown['PYG'], [
            {'value': '100000.00', 'is_coin': False, 'quantity': 3, 'subtotal': '300000.00'},
        ])
        self.assertEqual(breakdown['USD'][1], {
            'value': '0.25', 'is_coin': True, 'quantity': 2, 'subtotal': '0.50',
        })

    def test_zero_quantities_are_not_queried(self, denom_objects):
        denom_objects.filter.return_value = queryset_mock([self.denoms[1]])
        CashService.totalize_denomination_count({1: 0, 2: 1, 3: 0})
        denom_objects.filter.assert_called_once_with(pk__in=[2])

    def test_negative_quantity_is_rejected(self, denom_objects):
        denom_objects.filter.return_value = queryset_mock([self.denoms[1]])
        with self.assertRaisesMessage(ValidationError, 'no pueden ser negativas'):
            CashService.totalize_denomination_count({2: -1})


@patch(f'{SERVICES}.CashMovement')
@patch(f'{SERVICES}.CashShift')
class RegisterMovementTests(NoDbAtomicMixin, SimpleTestCase):
    """Movimientos manuales que alimentan el arqueo: estado del turno, flujo y saldo."""

    def setUp(self):
        super().setUp()
        self.usd = fake_currency('USD', 2)
        self.cashier = SimpleNamespace(username='cajero1')

    def _locked(self, shift_cls, balance='100', is_open=True):
        locked = MagicMock(
            name='LockedShift', is_open=is_open, shift_number='SHIFT-X', cashier=self.cashier,
            keycloak_user_id='kc-shift',
        )
        locked.calculate_current_balance.return_value = Decimal(balance)
        shift_cls.objects.select_for_update.return_value.get.return_value = locked
        return locked

    def _register(self, movement_type, amount, **kwargs):
        return CashService.register_movement(
            shift=MagicMock(pk=1), movement_type=movement_type, currency=self.usd,
            amount=amount, concept='Prueba', **kwargs,
        )

    def test_closed_shift_rejects_movements(self, shift_cls, movement_cls):
        self._locked(shift_cls, is_open=False)
        with self.assertRaisesMessage(CashShiftError, 'turno cerrado'):
            self._register(MovementType.MANUAL_DEPOSIT, '10')
        movement_cls.objects.create.assert_not_called()

    def test_non_positive_amount_is_rejected(self, shift_cls, movement_cls):
        self._locked(shift_cls)
        with self.assertRaises(ValidationError):
            self._register(MovementType.MANUAL_DEPOSIT, '0')
        movement_cls.objects.create.assert_not_called()

    def test_deposit_infers_inflow_and_increases_balance(self, shift_cls, movement_cls):
        self._locked(shift_cls, balance='100')
        self._register(MovementType.MANUAL_DEPOSIT, '50')
        kwargs = movement_cls.objects.create.call_args.kwargs
        self.assertEqual(kwargs['flow'], MovementFlow.IN)
        self.assertEqual(kwargs['previous_balance'], Decimal('100'))
        self.assertEqual(kwargs['resulting_balance'], Decimal('150'))
        self.assertIs(kwargs['cashier'], self.cashier)
        self.assertEqual(kwargs['keycloak_user_id'], 'kc-shift')

    def test_shortage_adjustment_infers_outflow(self, shift_cls, movement_cls):
        self._locked(shift_cls, balance='100')
        self._register(MovementType.SHORTAGE_ADJUSTMENT, '30')
        kwargs = movement_cls.objects.create.call_args.kwargs
        self.assertEqual(kwargs['flow'], MovementFlow.OUT)
        self.assertEqual(kwargs['resulting_balance'], Decimal('70'))

    def test_withdrawal_above_balance_is_blocked(self, shift_cls, movement_cls):
        self._locked(shift_cls, balance='100')
        with self.assertRaises(InsufficientCashBalanceError):
            self._register(MovementType.MANUAL_WITHDRAWAL, '100.01')
        movement_cls.objects.create.assert_not_called()
