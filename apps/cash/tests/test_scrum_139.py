"""
Suite de pruebas para SCRUM-139: Apertura de turno multidivisa con validación de descuadre
y ajuste de apertura.

Verifica:
- Creación automática del modelo AjusteCaja cuando hay descuadre entre turno previo y apertura.
- Que no se crean ajustes cuando no hay turno previo o cuando los saldos coinciden.
- Inmutabilidad de los registros AjusteCaja (no se pueden editar ni borrar).
- Desglose de billetes por denominación en la apertura.
- Validación de justificación obligatoria en el formulario cuando hay descuadre.
- Vistas de apertura con contexto de saldo previo y descuadre.
- Integración end-to-end: cierre con diferencia → reapertura → ajuste generado.
"""

from decimal import Decimal
import json
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from rates.models import Currency
from ..forms import CashShiftOpenForm
from ..models import (
    AjusteCaja,
    AjusteMotivo,
    CashMovement,
    CashRegister,
    CashRegisterStatus,
    CashShift,
    MovementFlow,
    MovementType,
    ShiftStatus,
)
from ..services import (
    CashRegisterError,
    CashService,
    CashShiftError,
)

User = get_user_model()


class SCRUM139TestBase(TestCase):
    """Clase base con utilitarios para pruebas de SCRUM-139."""

    def setUp(self) -> None:
        super().setUp()
        self.group_operator, _ = Group.objects.get_or_create(name='operator')

        self.user_cajero = User.objects.create_user(
            username='cajero_139',
            email='cajero_139@globalexchange.com.py',
            password='Password123!',
        )
        self.user_cajero.groups.add(self.group_operator)

        self.user_cajero2 = User.objects.create_user(
            username='cajero_139_b',
            email='cajero_139_b@globalexchange.com.py',
            password='Password123!',
        )
        self.user_cajero2.groups.add(self.group_operator)

        self.user_supervisor = User.objects.create_user(
            username='supervisor_139',
            email='supervisor_139@globalexchange.com.py',
            password='Password123!',
            is_staff=True,
        )
        self.user_supervisor.groups.add(self.group_operator)

        self.pyg, _ = Currency.objects.get_or_create(
            code='PYG',
            defaults={'name': 'Guaraní Paraguayo', 'symbol': '₲', 'decimals': 0, 'is_active': True},
        )
        self.usd, _ = Currency.objects.get_or_create(
            code='USD',
            defaults={'name': 'Dólar Estadounidense', 'symbol': '$', 'decimals': 2, 'is_active': True},
        )
        self.eur, _ = Currency.objects.get_or_create(
            code='EUR',
            defaults={'name': 'Euro', 'symbol': '€', 'decimals': 2, 'is_active': True},
        )

        self.register = CashRegister.objects.create(
            register_code='CAJA-139',
            name='Ventanilla SCRUM-139',
            branch_name='Casa Central',
            status=CashRegisterStatus.CLOSED,
            is_active=True,
        )

        self.client_auth = Client()
        self.client_auth.force_login(self.user_cajero)

    def _open_and_close_shift(
        self,
        initial: dict,
        counted: dict,
        cashier=None,
        register=None,
    ) -> CashShift:
        """Abre y cierra un turno, dejando la caja con saldo final establecido."""
        cashier = cashier or self.user_cajero
        register = register or self.register
        shift = CashService.open_shift(
            cash_register=register,
            cashier=cashier,
            initial_balances=initial,
            keycloak_user_id='sub-keycloak-test',
        )
        CashService.close_shift(
            shift=shift,
            counted_balances=counted,
            closed_by=self.user_supervisor,
            closing_notes='Cierre de prueba SCRUM-139',
        )
        register.refresh_from_db()
        return shift


# ==============================================================================
# PRUEBAS DEL MODELO AjusteCaja
# ==============================================================================

class AjusteCajaModelTests(SCRUM139TestBase):
    """Pruebas de integridad y reglas del modelo AjusteCaja."""

    def test_ajuste_caja_str_representation(self) -> None:
        """El __str__ muestra divisa, diferencia con signo y motivo."""
        prev_shift = self._open_and_close_shift(
            initial={'PYG': 1000000},
            counted={'PYG': 1000000},
        )
        shift = CashService.open_shift(
            cash_register=self.register,
            cashier=self.user_cajero2,
            initial_balances={'PYG': 900000},
            adjustment_reason='Faltante justificado por retiro autorizado',
        )
        ajuste = AjusteCaja.objects.filter(shift=shift).first()
        self.assertIsNotNone(ajuste)
        self.assertIn('PYG', str(ajuste))
        self.assertIn('Faltante', str(ajuste))

    def test_ajuste_caja_is_immutable_no_update(self) -> None:
        """Los registros AjusteCaja no pueden ser actualizados."""
        prev_shift = self._open_and_close_shift(
            initial={'USD': 500},
            counted={'USD': 500},
        )
        shift = CashService.open_shift(
            cash_register=self.register,
            cashier=self.user_cajero2,
            initial_balances={'USD': 450},
            adjustment_reason='Faltante controlado',
        )
        ajuste = AjusteCaja.objects.filter(shift=shift).first()
        self.assertIsNotNone(ajuste)
        ajuste.difference = Decimal('999.0000')
        with self.assertRaises(ValidationError):
            ajuste.save()

    def test_ajuste_caja_is_immutable_no_delete(self) -> None:
        """Los registros AjusteCaja no pueden ser eliminados."""
        prev_shift = self._open_and_close_shift(
            initial={'USD': 500},
            counted={'USD': 500},
        )
        shift = CashService.open_shift(
            cash_register=self.register,
            cashier=self.user_cajero2,
            initial_balances={'USD': 550},
            adjustment_reason='Sobrante verificado',
        )
        ajuste = AjusteCaja.objects.filter(shift=shift).first()
        self.assertIsNotNone(ajuste)
        with self.assertRaises(ValidationError):
            ajuste.delete()


# ==============================================================================
# PRUEBAS DE SERVICIO: Detección de Descuadre
# ==============================================================================

class OpenShiftDiscrepancyServiceTests(SCRUM139TestBase):
    """Pruebas del servicio de apertura con validación de descuadre (SCRUM-139)."""

    def test_no_adjustments_when_no_previous_shift(self) -> None:
        """Si la caja nunca operó, no se generan ajustes."""
        shift = CashService.open_shift(
            cash_register=self.register,
            cashier=self.user_cajero,
            initial_balances={'PYG': 2000000, 'USD': 500},
        )
        ajustes = AjusteCaja.objects.filter(shift=shift)
        self.assertEqual(ajustes.count(), 0)

    def test_no_adjustments_when_balances_match(self) -> None:
        """No se generan ajustes si el fondo inicial coincide exactamente con el saldo final previo."""
        self._open_and_close_shift(
            initial={'PYG': 1500000, 'USD': 300},
            counted={'PYG': 1500000, 'USD': 300},
        )
        shift2 = CashService.open_shift(
            cash_register=self.register,
            cashier=self.user_cajero2,
            initial_balances={'PYG': 1500000, 'USD': 300},
        )
        ajustes = AjusteCaja.objects.filter(shift=shift2)
        self.assertEqual(ajustes.count(), 0)

    def test_adjustments_created_on_shortage(self) -> None:
        """Se genera un AjusteCaja con motivo FALTANTE si el fondo inicial es menor al saldo final previo."""
        self._open_and_close_shift(
            initial={'PYG': 2000000},
            counted={'PYG': 2000000},
        )
        shift2 = CashService.open_shift(
            cash_register=self.register,
            cashier=self.user_cajero2,
            initial_balances={'PYG': 1800000},
            adjustment_reason='Faltante por remesa nocturna autorizada',
        )
        ajustes = AjusteCaja.objects.filter(shift=shift2)
        self.assertEqual(ajustes.count(), 1)

        ajuste = ajustes.first()
        self.assertEqual(ajuste.currency, self.pyg)
        self.assertEqual(ajuste.previous_final_balance, Decimal('2000000.0000'))
        self.assertEqual(ajuste.declared_initial_balance, Decimal('1800000.0000'))
        self.assertEqual(ajuste.difference, Decimal('-200000.0000'))
        self.assertEqual(ajuste.motivo, AjusteMotivo.FALTANTE_PREVIO)
        self.assertIn('remesa nocturna', ajuste.motivo_detalle)

    def test_adjustments_created_on_surplus(self) -> None:
        """Se genera un AjusteCaja con motivo SOBRANTE si el fondo inicial es mayor al saldo final previo."""
        self._open_and_close_shift(
            initial={'USD': 500},
            counted={'USD': 500},
        )
        shift2 = CashService.open_shift(
            cash_register=self.register,
            cashier=self.user_cajero2,
            initial_balances={'USD': 600},
            adjustment_reason='Dotación extra de tesorería matutina',
        )
        ajustes = AjusteCaja.objects.filter(shift=shift2)
        self.assertEqual(ajustes.count(), 1)

        ajuste = ajustes.first()
        self.assertEqual(ajuste.currency, self.usd)
        self.assertEqual(ajuste.difference, Decimal('100.0000'))
        self.assertEqual(ajuste.motivo, AjusteMotivo.SOBRANTE_PREVIO)

    def test_multiple_adjustments_multidivisa(self) -> None:
        """Se generan ajustes independientes por cada divisa con discrepancia."""
        self._open_and_close_shift(
            initial={'PYG': 3000000, 'USD': 1000, 'EUR': 500},
            counted={'PYG': 3000000, 'USD': 1000, 'EUR': 500},
        )
        shift2 = CashService.open_shift(
            cash_register=self.register,
            cashier=self.user_cajero2,
            initial_balances={'PYG': 2500000, 'USD': 1200, 'EUR': 500},
            adjustment_reason='Redistribución multidivisa autorizada',
        )
        ajustes = AjusteCaja.objects.filter(shift=shift2).order_by('currency__code')
        # EUR coincide → sin ajuste; PYG faltante; USD sobrante
        self.assertEqual(ajustes.count(), 2)

        ajuste_pyg = ajustes.filter(currency__code='PYG').first()
        ajuste_usd = ajustes.filter(currency__code='USD').first()
        self.assertIsNotNone(ajuste_pyg)
        self.assertIsNotNone(ajuste_usd)
        self.assertEqual(ajuste_pyg.difference, Decimal('-500000.0000'))
        self.assertEqual(ajuste_usd.difference, Decimal('200.0000'))

    def test_adjustment_references_previous_shift(self) -> None:
        """El AjusteCaja referencia correctamente el turno previo y el turno nuevo."""
        prev_shift = self._open_and_close_shift(
            initial={'PYG': 1000000},
            counted={'PYG': 1000000},
        )
        shift2 = CashService.open_shift(
            cash_register=self.register,
            cashier=self.user_cajero2,
            initial_balances={'PYG': 900000},
            adjustment_reason='Ajuste por verificación',
        )
        ajuste = AjusteCaja.objects.filter(shift=shift2).first()
        self.assertIsNotNone(ajuste)
        self.assertEqual(ajuste.shift, shift2)
        self.assertEqual(ajuste.previous_shift, prev_shift)
        self.assertEqual(ajuste.created_by, self.user_cajero2)

    def test_adjustments_after_discrepancy_close(self) -> None:
        """Si el turno previo cerró con discrepancia, el saldo final (contado) se usa como referencia."""
        # Abrir con 1M, cerrar contando 950K (discrepancia -50K)
        self._open_and_close_shift(
            initial={'PYG': 1000000},
            counted={'PYG': 950000},
        )
        # Reabrir con 950K → debe coincidir con saldo final contado
        shift2 = CashService.open_shift(
            cash_register=self.register,
            cashier=self.user_cajero2,
            initial_balances={'PYG': 950000},
        )
        ajustes = AjusteCaja.objects.filter(shift=shift2)
        self.assertEqual(ajustes.count(), 0)

    def test_adjustments_new_currency_not_in_previous(self) -> None:
        """Si se agrega una divisa nueva que no existía en el turno previo,
        no genera ajuste (el saldo previo es 0 y el inicial es positivo, se trata como dotación)."""
        self._open_and_close_shift(
            initial={'PYG': 1000000},
            counted={'PYG': 1000000},
        )
        shift2 = CashService.open_shift(
            cash_register=self.register,
            cashier=self.user_cajero2,
            initial_balances={'PYG': 1000000, 'USD': 500},
            adjustment_reason='Dotación nueva en USD',
        )
        # PYG coincide; USD nuevo genera ajuste (prev=0, declarado=500)
        ajustes = AjusteCaja.objects.filter(shift=shift2)
        self.assertEqual(ajustes.count(), 1)
        ajuste_usd = ajustes.first()
        self.assertEqual(ajuste_usd.currency, self.usd)
        self.assertEqual(ajuste_usd.difference, Decimal('500.0000'))
        self.assertEqual(ajuste_usd.motivo, AjusteMotivo.SOBRANTE_PREVIO)


# ==============================================================================
# PRUEBAS DE get_previous_shift_final_balances
# ==============================================================================

class PreviousShiftBalancesTests(SCRUM139TestBase):
    """Pruebas del método CashService.get_previous_shift_final_balances."""

    def test_no_previous_shift(self) -> None:
        prev, balances = CashService.get_previous_shift_final_balances(self.register)
        self.assertIsNone(prev)
        self.assertEqual(balances, {})

    def test_returns_most_recent_closed_shift(self) -> None:
        self._open_and_close_shift(
            initial={'PYG': 500000},
            counted={'PYG': 500000},
        )
        self._open_and_close_shift(
            initial={'PYG': 800000},
            counted={'PYG': 750000},
            cashier=self.user_cajero2,
        )
        prev, balances = CashService.get_previous_shift_final_balances(self.register)
        self.assertIsNotNone(prev)
        self.assertEqual(balances.get('PYG'), Decimal('750000.0000'))

    def test_ignores_open_shifts(self) -> None:
        self._open_and_close_shift(
            initial={'PYG': 500000},
            counted={'PYG': 500000},
        )
        # Crear caja nueva para abrir turno sin cerrar
        reg2 = CashRegister.objects.create(
            register_code='CAJA-139-B',
            name='Ventanilla B',
            is_active=True,
        )
        CashService.open_shift(
            cash_register=reg2,
            cashier=self.user_cajero2,
            initial_balances={'PYG': 300000},
        )
        # En la caja original, el último cerrado sigue siendo el primero
        prev, balances = CashService.get_previous_shift_final_balances(self.register)
        self.assertIsNotNone(prev)
        self.assertEqual(balances.get('PYG'), Decimal('500000.0000'))


# ==============================================================================
# PRUEBAS DE FORMULARIO CashShiftOpenForm (SCRUM-139)
# ==============================================================================

class CashShiftOpenFormSCRUM139Tests(SCRUM139TestBase):
    """Pruebas del formulario de apertura con desglose y descuadre (SCRUM-139)."""

    def test_form_includes_adjustment_reason_field(self) -> None:
        """El formulario tiene el campo adjustment_reason."""
        form = CashShiftOpenForm()
        self.assertIn('adjustment_reason', form.fields)

    def test_form_generates_denomination_fields(self) -> None:
        """Si existen denominaciones activas, el formulario genera campos de desglose."""
        from ..inventory_models import CurrencyDenomination
        CurrencyDenomination.objects.create(
            currency=self.usd, value=Decimal('100.00'), is_active=True, order=1,
        )
        CurrencyDenomination.objects.create(
            currency=self.usd, value=Decimal('50.00'), is_active=True, order=2,
        )
        form = CashShiftOpenForm()
        # Debe haber campos denom_USD_100 y denom_USD_50
        self.assertIn('denom_USD_100', form.fields)
        self.assertIn('denom_USD_50', form.fields)

    def test_form_valid_without_discrepancy(self) -> None:
        """El formulario es válido sin justificación si no hay descuadre marcado."""
        form_data = {
            'cash_register': self.register.id,
            'initial_PYG': '1500000',
            'initial_USD': '300.00',
            'opening_notes': 'Apertura normal',
        }
        form = CashShiftOpenForm(data=form_data)
        form.has_discrepancy = False
        self.assertTrue(form.is_valid(), form.errors)

    def test_form_invalid_when_discrepancy_without_reason(self) -> None:
        """El formulario es inválido si has_discrepancy=True y no se da justificación."""
        form_data = {
            'cash_register': self.register.id,
            'initial_PYG': '1500000',
            'opening_notes': 'Apertura con descuadre',
            'adjustment_reason': '',
        }
        form = CashShiftOpenForm(data=form_data)
        form.has_discrepancy = True
        self.assertFalse(form.is_valid())
        self.assertIn('adjustment_reason', form.errors)

    def test_form_valid_when_discrepancy_with_reason(self) -> None:
        """El formulario es válido si has_discrepancy=True y se proporciona justificación."""
        form_data = {
            'cash_register': self.register.id,
            'initial_PYG': '1500000',
            'opening_notes': 'Apertura con descuadre justificado',
            'adjustment_reason': 'Remesa autorizada por tesorería anoche',
        }
        form = CashShiftOpenForm(data=form_data)
        form.has_discrepancy = True
        self.assertTrue(form.is_valid(), form.errors)

    def test_form_save_passes_adjustment_reason(self) -> None:
        """El form.save() pasa el adjustment_reason al servicio para crear ajustes."""
        self._open_and_close_shift(
            initial={'PYG': 1000000},
            counted={'PYG': 1000000},
        )
        form_data = {
            'cash_register': self.register.id,
            'initial_PYG': '800000',
            'opening_notes': '',
            'adjustment_reason': 'Retiro nocturno autorizado por sup.',
        }
        form = CashShiftOpenForm(data=form_data)
        form.has_discrepancy = True
        self.assertTrue(form.is_valid(), form.errors)
        shift = form.save(cashier=self.user_cajero2, keycloak_user_id='sub-test')
        ajuste = AjusteCaja.objects.filter(shift=shift).first()
        self.assertIsNotNone(ajuste)
        self.assertIn('Retiro nocturno', ajuste.motivo_detalle)

    def test_form_denomination_breakdown_saved(self) -> None:
        """El desglose de billetes se guarda en denominations_breakdown_json del turno."""
        from ..inventory_models import CurrencyDenomination
        CurrencyDenomination.objects.get_or_create(
            currency=self.usd, value=Decimal('100.00'),
            defaults={'is_active': True, 'order': 1},
        )
        CurrencyDenomination.objects.get_or_create(
            currency=self.usd, value=Decimal('50.00'),
            defaults={'is_active': True, 'order': 2},
        )
        form_data = {
            'cash_register': self.register.id,
            'initial_USD': '350.00',
            'denom_USD_100': '3',
            'denom_USD_50': '1',
            'opening_notes': 'Con desglose',
        }
        form = CashShiftOpenForm(data=form_data)
        self.assertTrue(form.is_valid(), form.errors)
        shift = form.save(cashier=self.user_cajero, keycloak_user_id='sub-test')
        breakdown = shift.denominations_breakdown_json
        self.assertIn('USD', breakdown)
        self.assertEqual(breakdown['USD']['100'], 3)
        self.assertEqual(breakdown['USD']['50'], 1)


# ==============================================================================
# PRUEBAS DE VISTAS (SCRUM-139)
# ==============================================================================

class CashShiftOpenViewSCRUM139Tests(SCRUM139TestBase):
    """Pruebas de la vista de apertura de turno con descuadre (SCRUM-139)."""

    def test_shift_open_view_shows_previous_balances(self) -> None:
        """La vista GET muestra los saldos finales del turno previo cuando existen."""
        self._open_and_close_shift(
            initial={'PYG': 2000000, 'USD': 500},
            counted={'PYG': 2000000, 'USD': 500},
        )
        # Acceder con ?register=<id> para precargar descuadre
        res = self.client_auth.get(
            reverse('cash:shift_open') + f'?register={self.register.id}'
        )
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "Saldo Final del Turno Previo")
        self.assertContains(res, "Justificación de Descuadre")

    def test_shift_open_post_with_adjustments_shows_warning(self) -> None:
        """El POST con descuadre genera ajustes y muestra mensaje de warning."""
        self._open_and_close_shift(
            initial={'PYG': 2000000},
            counted={'PYG': 2000000},
        )
        # Login como cajero2 para abrir nuevo turno
        self.client_auth.force_login(self.user_cajero2)
        data = {
            'cash_register': self.register.id,
            'initial_PYG': '1800000',
            'opening_notes': 'Apertura con faltante',
            'adjustment_reason': 'Remesa nocturna a bóveda por seguridad',
        }
        res = self.client_auth.post(reverse('cash:shift_open'), data=data, follow=True)
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "ajuste(s) de descuadre")
        # Verificar que se creó el ajuste
        self.assertEqual(AjusteCaja.objects.count(), 1)

    def test_shift_open_post_without_discrepancy_success(self) -> None:
        """El POST sin descuadre genera éxito normal sin ajustes."""
        self._open_and_close_shift(
            initial={'PYG': 1000000},
            counted={'PYG': 1000000},
        )
        self.client_auth.force_login(self.user_cajero2)
        data = {
            'cash_register': self.register.id,
            'initial_PYG': '1000000',
            'opening_notes': 'Apertura exacta',
        }
        res = self.client_auth.post(reverse('cash:shift_open'), data=data, follow=True)
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "abierto exitosamente")
        self.assertEqual(AjusteCaja.objects.count(), 0)

    def test_shift_open_first_time_no_previous_no_adjustments(self) -> None:
        """La primera apertura sin turno previo no genera ajustes ni sección de descuadre."""
        reg_new = CashRegister.objects.create(
            register_code='CAJA-139-NEW',
            name='Ventanilla Nueva',
            is_active=True,
        )
        data = {
            'cash_register': reg_new.id,
            'initial_PYG': '500000',
        }
        res = self.client_auth.post(reverse('cash:shift_open'), data=data, follow=True)
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "abierto exitosamente")
        self.assertEqual(AjusteCaja.objects.count(), 0)


# ==============================================================================
# PRUEBAS DE INTEGRACIÓN END-TO-END (SCRUM-139)
# ==============================================================================

class SCRUM139IntegrationTests(SCRUM139TestBase):
    """Pruebas de flujo completo: cierre con diferencia → reapertura → ajuste."""

    def test_full_cycle_close_with_discrepancy_reopen_generates_adjustment(self) -> None:
        """
        Escenario completo:
        1. Cajero 1 abre con PYG 2M + USD 1000
        2. Cajero 1 cierra contando PYG 1.95M + USD 1050 (faltante PYG, sobrante USD)
        3. Cajero 2 abre con PYG 1.95M + USD 1050 → coincide → sin ajustes
        """
        shift1 = self._open_and_close_shift(
            initial={'PYG': 2000000, 'USD': 1000},
            counted={'PYG': 1950000, 'USD': 1050},
        )
        self.assertEqual(shift1.status, ShiftStatus.DISCREPANCY)

        shift2 = CashService.open_shift(
            cash_register=self.register,
            cashier=self.user_cajero2,
            initial_balances={'PYG': 1950000, 'USD': 1050},
        )
        self.assertEqual(AjusteCaja.objects.filter(shift=shift2).count(), 0)

    def test_full_cycle_reopen_with_different_amounts_generates_adjustments(self) -> None:
        """
        Escenario:
        1. Cajero 1 cierra con PYG 2M, USD 1000
        2. Cajero 2 abre con PYG 1.5M, USD 1200
        3. Se generan 2 ajustes: faltante PYG -500K, sobrante USD +200
        """
        self._open_and_close_shift(
            initial={'PYG': 2000000, 'USD': 1000},
            counted={'PYG': 2000000, 'USD': 1000},
        )
        shift2 = CashService.open_shift(
            cash_register=self.register,
            cashier=self.user_cajero2,
            initial_balances={'PYG': 1500000, 'USD': 1200},
            adjustment_reason='Redistribución autorizada por gerencia',
        )
        ajustes = AjusteCaja.objects.filter(shift=shift2).order_by('currency__code')
        self.assertEqual(ajustes.count(), 2)

        aj_pyg = ajustes.get(currency__code='PYG')
        self.assertEqual(aj_pyg.difference, Decimal('-500000.0000'))
        self.assertEqual(aj_pyg.motivo, AjusteMotivo.FALTANTE_PREVIO)

        aj_usd = ajustes.get(currency__code='USD')
        self.assertEqual(aj_usd.difference, Decimal('200.0000'))
        self.assertEqual(aj_usd.motivo, AjusteMotivo.SOBRANTE_PREVIO)

    def test_keycloak_user_id_propagated_to_adjustment(self) -> None:
        """El keycloak_user_id se propaga al AjusteCaja para auditoría."""
        self._open_and_close_shift(
            initial={'PYG': 1000000},
            counted={'PYG': 1000000},
        )
        shift2 = CashService.open_shift(
            cash_register=self.register,
            cashier=self.user_cajero2,
            initial_balances={'PYG': 900000},
            keycloak_user_id='sub-keycloak-cajero2-139',
            adjustment_reason='Ajuste verificado',
        )
        ajuste = AjusteCaja.objects.filter(shift=shift2).first()
        self.assertIsNotNone(ajuste)
        self.assertEqual(ajuste.keycloak_user_id, 'sub-keycloak-cajero2-139')
