"""
Suite de pruebas para SCRUM-140: arqueo teórico en vivo y cierre ciego por billetes.

Verifica:
- Bloqueo de turnos cerrados: no se reabren ni admiten movimientos nuevos.
- Cierre ciego con conteo por denominación: totales, desglose persistido y apertura intacta.
- Respaldo al total declarado cuando la divisa no tiene denominaciones; error si falta el conteo.
- Pantalla de arqueo en vivo restringida a admin/operador y API con últimos movimientos.
"""

from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.test import Client, TestCase
from django.urls import reverse

from rates.models import Currency
from ..forms import BlindReconciliationForm
from ..inventory_models import CurrencyDenomination
from ..models import (
    CashMovement,
    CashRegister,
    CashRegisterStatus,
    CashShift,
    MovementFlow,
    MovementType,
    ShiftStatus,
)
from ..services import CashService, CashShiftError

User = get_user_model()


class SCRUM140TestBase(TestCase):
    """Datos comunes: cajero, operador, caja, divisas y denominaciones de USD."""

    def setUp(self) -> None:
        super().setUp()
        group_cajero, _ = Group.objects.get_or_create(name='cajero')
        group_operator, _ = Group.objects.get_or_create(name='operator')

        self.cajero = User.objects.create_user(username='cajero_140', password='Password123!')
        self.cajero.groups.add(group_cajero)
        self.operador = User.objects.create_user(username='operador_140', password='Password123!')
        self.operador.groups.add(group_operator)

        self.pyg, _ = Currency.objects.get_or_create(
            code='PYG',
            defaults={'name': 'Guaraní Paraguayo', 'symbol': '₲', 'decimals': 0, 'is_active': True},
        )
        self.usd, _ = Currency.objects.get_or_create(
            code='USD',
            defaults={'name': 'Dólar Estadounidense', 'symbol': '$', 'decimals': 2, 'is_active': True},
        )
        # Solo USD tiene denominaciones: PYG se declara por total.
        CurrencyDenomination.objects.filter(currency__in=[self.pyg, self.usd]).delete()
        self.usd_100 = CurrencyDenomination.objects.create(currency=self.usd, value=Decimal('100'), order=1)
        self.usd_20 = CurrencyDenomination.objects.create(currency=self.usd, value=Decimal('20'), order=2)

        self.register = CashRegister.objects.create(
            register_code='CAJA-140',
            name='Ventanilla SCRUM-140',
            branch_name='Casa Central',
            status=CashRegisterStatus.CLOSED,
            is_active=True,
        )

    def _open(self, initial=None, adjustment_reason: str = '') -> CashShift:
        self.register.refresh_from_db()
        return CashService.open_shift(
            cash_register=self.register,
            cashier=self.cajero,
            initial_balances=initial or {'PYG': 1000000, 'USD': 500},
            keycloak_user_id='sub-140',
            adjustment_reason=adjustment_reason,
        )

    def _close(self, shift: CashShift, counted: dict) -> CashShift:
        return CashService.close_shift(
            shift=shift,
            counted_balances=counted,
            closed_by=self.operador,
            closing_notes='Cierre de prueba SCRUM-140',
        )

    def _deposit(self, shift: CashShift, amount, concept: str) -> None:
        CashService.register_movement(
            shift=shift, movement_type=MovementType.MANUAL_DEPOSIT, currency=self.usd, amount=amount,
            concept=concept, cashier=self.cajero, flow=MovementFlow.IN,
        )

    def _client(self, user) -> Client:
        client = Client()
        client.force_login(user)
        return client


# ==============================================================================
# SCRUM-140: BLOQUEO DE TURNOS CERRADOS
# ==============================================================================

class ClosedShiftLockTests(SCRUM140TestBase):
    """Un turno cerrado es terminal: no vuelve a abrirse ni recibe movimientos."""

    def test_closed_shift_cannot_be_reopened(self) -> None:
        shift = self._close(self._open(), {'PYG': 1000000, 'USD': 500})
        self.assertTrue(shift.is_closed)
        shift.status = ShiftStatus.OPEN
        with self.assertRaises(ValidationError):
            shift.save()
        shift.refresh_from_db()
        self.assertEqual(shift.status, ShiftStatus.RECONCILED)

    def test_discrepancy_shift_cannot_change_status(self) -> None:
        shift = self._close(self._open(), {'PYG': 990000, 'USD': 500})
        self.assertEqual(shift.status, ShiftStatus.DISCREPANCY)
        shift.status = ShiftStatus.RECONCILED
        with self.assertRaises(ValidationError):
            shift.save()

    def test_closed_shift_still_saves_without_status_change(self) -> None:
        shift = self._close(self._open(), {'PYG': 1000000, 'USD': 500})
        shift.closing_notes = 'Nota corregida'
        shift.save()
        shift.refresh_from_db()
        self.assertEqual(shift.closing_notes, 'Nota corregida')

    def test_no_movements_on_closed_shift(self) -> None:
        shift = self._close(self._open(), {'PYG': 1000000, 'USD': 500})
        with self.assertRaises((ValidationError, CashShiftError)):
            self._deposit(shift, 10, 'Ingreso tardío')
        self.assertFalse(CashMovement.objects.filter(shift=shift, concept='Ingreso tardío').exists())

    def test_closing_twice_fails_and_keeps_first_result(self) -> None:
        shift = self._close(self._open(), {'PYG': 1000000, 'USD': 500})
        with self.assertRaises(Exception):
            self._close(shift, {'PYG': 1, 'USD': 1})
        shift.refresh_from_db()
        self.assertEqual(shift.status, ShiftStatus.RECONCILED)
        self.assertEqual(Decimal(str(shift.final_balances_json['PYG'])), Decimal('1000000'))


# ==============================================================================
# SCRUM-140: CIERRE CIEGO CON CONTEO DE BILLETES
# ==============================================================================

class TotalizeDenominationTests(SCRUM140TestBase):

    def test_totalize_counts_and_breakdown(self) -> None:
        totals, breakdown = CashService.totalize_denomination_count(
            {self.usd_100.pk: 4, self.usd_20.pk: 5}
        )
        self.assertEqual(totals['USD'], Decimal('500'))
        quantities = {Decimal(row['value']): row['quantity'] for row in breakdown['USD']}
        self.assertEqual(quantities, {Decimal('100'): 4, Decimal('20'): 5})

    def test_totalize_ignores_zero_quantities(self) -> None:
        totals, breakdown = CashService.totalize_denomination_count({self.usd_100.pk: 0})
        self.assertEqual(totals.get('USD', Decimal('0')), Decimal('0'))
        self.assertFalse(breakdown.get('USD'))


class BlindReconciliationFormTests(SCRUM140TestBase):

    def test_form_builds_denomination_fields(self) -> None:
        form = BlindReconciliationForm(shift=self._open())
        self.assertIn(f'denom_{self.usd_100.pk}', form.fields)
        self.assertIn(f'denom_{self.usd_20.pk}', form.fields)
        # USD se cuenta por billetes, PYG solo por total.
        self.assertFalse(form.fields['counted_USD'].required)
        self.assertTrue(form.fields['counted_PYG'].required)

    def test_close_by_denominations_sets_totals(self) -> None:
        shift = self._open()
        shift.refresh_from_db()
        opening_breakdown = dict(shift.denominations_breakdown_json or {})
        form = BlindReconciliationForm(shift=shift, data={
            f'denom_{self.usd_100.pk}': '4',
            f'denom_{self.usd_20.pk}': '5',
            'counted_PYG': '1000000',
            'closing_notes': 'Cierre por billetes',
        })
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(Decimal(str(form.cleaned_data['counted_balances']['USD'])), Decimal('500'))
        closed = form.save(closed_by=self.operador)
        self.assertEqual(closed.status, ShiftStatus.RECONCILED)
        self.assertIn('USD', closed.closing_denominations_json)
        # El desglose de apertura no se pisa con el del cierre.
        self.assertEqual(closed.denominations_breakdown_json or {}, opening_breakdown)

    def test_close_falls_back_to_declared_total(self) -> None:
        form = BlindReconciliationForm(shift=self._open(), data={
            'counted_USD': '480',
            'counted_PYG': '1000000',
        })
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(Decimal(str(form.cleaned_data['counted_balances']['USD'])), Decimal('480'))

    def test_missing_count_is_an_error(self) -> None:
        form = BlindReconciliationForm(shift=self._open(), data={'counted_PYG': '1000000'})
        self.assertFalse(form.is_valid())
        self.assertIn('USD', str(form.errors))


class BlindCloseViewTests(SCRUM140TestBase):

    def test_close_screen_does_not_reveal_expected_balance(self) -> None:
        shift = self._open(initial={'PYG': 1234567, 'USD': 500})
        res = self._client(self.cajero).get(reverse('cash:shift_close', args=[shift.pk]))
        self.assertEqual(res.status_code, 200)
        self.assertTemplateUsed(res, 'cash/cash_shift_close.html')
        self.assertNotContains(res, '1234567')
        self.assertNotContains(res, '1.234.567')

    def test_close_post_redirects_to_detail(self) -> None:
        shift = self._open()
        res = self._client(self.cajero).post(reverse('cash:shift_close', args=[shift.pk]), {
            f'denom_{self.usd_100.pk}': '5',
            'counted_PYG': '1000000',
        })
        self.assertRedirects(res, reverse('cash:shift_detail', args=[shift.pk]), fetch_redirect_response=False)
        shift.refresh_from_db()
        self.assertEqual(shift.status, ShiftStatus.RECONCILED)


# ==============================================================================
# SCRUM-140: ARQUEO TEÓRICO EN VIVO
# ==============================================================================

class LiveStatusViewTests(SCRUM140TestBase):

    def test_operator_sees_live_status(self) -> None:
        shift = self._open()
        self._deposit(shift, 120, 'Depósito de prueba')
        res = self._client(self.operador).get(reverse('cash:shift_status', args=[shift.pk]))
        self.assertEqual(res.status_code, 200)
        self.assertTemplateUsed(res, 'cash/cash_shift_status.html')
        usd_line = next(ln for ln in res.context['lines'] if ln['code'] == 'USD')
        self.assertEqual(usd_line['expected_balance'], Decimal('620'))
        self.assertContains(res, 'Depósito de prueba')

    def test_cashier_cannot_see_live_status(self) -> None:
        shift = self._open()
        res = self._client(self.cajero).get(reverse('cash:shift_status', args=[shift.pk]))
        # El mixin de roles redirige con aviso en lugar de mostrar el saldo teórico.
        self.assertEqual(res.status_code, 302)
        self.assertNotEqual(res.url, reverse('cash:shift_status', args=[shift.pk]))

    def test_api_includes_recent_movements(self) -> None:
        shift = self._open()
        self._deposit(shift, 50, 'Depósito API')
        res = self._client(self.operador).get(reverse('cash:api_shift_status', args=[shift.pk]))
        self.assertEqual(res.status_code, 200)
        concepts = [m['concept'] for m in res.json()['recent_movements']]
        self.assertIn('Depósito API', concepts)
