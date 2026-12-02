"""
Formularios para la gestión de Cajas, Turnos y Arqueo Ciego de Efectivo (apps.cash.forms).

Provee validaciones rigurosas y campos especializados para:
- :class:`CashShiftOpenForm`: Apertura formal de turno presencial con declaración de fondo inicial por divisa
  y desglose de billetes, con validación de descuadre contra turno previo (SCRUM-139).
- :class:`CashMovementForm`: Registro de movimientos manuales de caja (dotaciones, remesas y ajustes).
- :class:`BlindReconciliationForm`: Arqueo ciego de cierre físico con ingreso de billetes sin sesgo contable.
"""

from decimal import Decimal
import logging
from typing import Any, Dict, List, Optional

from django import forms
from django.core.exceptions import ValidationError

from rates.models import Currency
from .models import (
    CashMovement,
    CashRegister,
    CashRegisterStatus,
    CashShift,
    MovementFlow,
    MovementType,
    ShiftStatus,
)
from .services import CashService, CashShiftError, InsufficientCashBalanceError

logger = logging.getLogger(__name__)


class CashShiftOpenForm(forms.Form):
    """
    Formulario para la apertura formal de una sesión o turno de caja (RF-22, RN05, SCRUM-139).

    Permite seleccionar una caja física disponible, registrar los importes del fondo inicial
    en efectivo por cada divisa activa, ingresar desglose de billetes por denominación,
    y visualizar/justificar descuadres respecto al turno previo.
    """

    cash_register = forms.ModelChoiceField(
        queryset=CashRegister.objects.none(),
        empty_label="-- Seleccione una caja física habilitada --",
        label="Caja Registradora / Ventanilla",
        widget=forms.Select(attrs={
            'class': 'form-select',
            'required': 'required',
        }),
        help_text="Puesto físico de ventanilla en el que operará la jornada.",
    )
    opening_notes = forms.CharField(
        required=False,
        label="Observaciones de Apertura",
        widget=forms.Textarea(attrs={
            'class': 'form-textarea',
            'rows': 3,
            'placeholder': 'Observaciones, número de precinto o detalles del fondo de cambio asignado...',
        }),
    )
    adjustment_reason = forms.CharField(
        required=False,
        label="Justificación de Descuadre (SCRUM-139)",
        widget=forms.Textarea(attrs={
            'class': 'form-textarea',
            'rows': 2,
            'placeholder': 'Obligatorio si existe diferencia con el saldo final del turno previo...',
        }),
        help_text="Si el fondo inicial difiere del saldo final del turno anterior, "
                  "registre aquí la justificación formal.",
    )

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        # Filtrar exclusivamente cajas activas que no tengan turno abierto
        self.fields['cash_register'].queryset = CashRegister.objects.filter(
            is_active=True,
            status=CashRegisterStatus.CLOSED,
        ).order_by('branch_name', 'register_code')

        # Generar dinámicamente campos de fondo inicial para cada moneda activa
        currencies = Currency.objects.filter(is_active=True).order_by('code')
        self.currency_fields: List[Dict[str, Any]] = []

        # Pre-obtener denominaciones activas para desglose de billetes
        from .inventory_models import CurrencyDenomination
        denominations_by_currency: Dict[str, List] = {}
        for denom in CurrencyDenomination.objects.filter(is_active=True).select_related('currency').order_by('currency__code', '-value'):
            code = denom.currency.code
            denominations_by_currency.setdefault(code, []).append(denom)

        self.denomination_fields: List[Dict[str, Any]] = []

        for cur in currencies:
            field_name = f"initial_{cur.code}"
            decimals = cur.decimals if cur.decimals is not None else 2
            self.fields[field_name] = forms.DecimalField(
                required=False,
                min_value=Decimal('0.00'),
                max_digits=18,
                decimal_places=decimals,
                initial=Decimal('0.00'),
                label=f"Fondo Inicial en {cur.code} ({cur.symbol})",
                widget=forms.NumberInput(attrs={
                    'class': 'form-input currency-input',
                    'placeholder': f"0.{'0' * decimals}",
                    'step': '1' if decimals == 0 else f"0.{'0' * (decimals - 1)}1",
                }),
                help_text=f"Monto físico en billetes/monedas con el que se inicia la gaveta en {cur.name}.",
            )

            # Campos de desglose por denominación para esta divisa
            cur_denoms = denominations_by_currency.get(cur.code, [])
            denom_entries: List[Dict[str, Any]] = []
            for denom in cur_denoms:
                denom_field_name = f"denom_{cur.code}_{int(denom.value)}"
                self.fields[denom_field_name] = forms.IntegerField(
                    required=False,
                    min_value=0,
                    initial=0,
                    label=f"{denom.value:,.0f}" if denom.value % 1 == 0 else f"{denom.value:,.2f}",
                    widget=forms.NumberInput(attrs={
                        'class': 'form-input denom-input',
                        'placeholder': '0',
                        'data-currency': cur.code,
                        'data-value': str(denom.value),
                    }),
                )
                denom_entries.append({
                    'field_name': denom_field_name,
                    'denomination': denom,
                    'bound_field': self[denom_field_name],
                })

            self.currency_fields.append({
                'name': field_name,
                'currency': cur,
                'bound_field': self[field_name],
                'denominations': denom_entries,
            })

        # Información de descuadre pre-calculada (se rellena en la vista)
        self.previous_balances: Dict[str, Dict[str, Any]] = {}
        self.has_discrepancy: bool = False

    def clean_cash_register(self) -> CashRegister:
        register = self.cleaned_data.get('cash_register')
        if not register:
            raise ValidationError("Debe seleccionar una caja física para operar.")
        if register.is_open:
            raise ValidationError(f"La caja {register.register_code} ya posee un turno abierto en curso.")
        if not register.is_active:
            raise ValidationError(f"La caja {register.register_code} se encuentra deshabilitada administrativamente.")
        return register

    def clean(self) -> Dict[str, Any]:
        cleaned_data = super().clean()
        initial_balances: Dict[str, Any] = {}
        denominations_breakdown: Dict[str, Dict[str, int]] = {}

        for key, val in cleaned_data.items():
            if key.startswith('initial_'):
                cur_code = key.replace('initial_', '').upper()
                amt = val if val is not None else Decimal('0.00')
                if amt < Decimal('0.00'):
                    self.add_error(key, "El fondo inicial no puede ser negativo.")
                initial_balances[cur_code] = amt

            elif key.startswith('denom_'):
                parts = key.split('_', 2)  # denom_CUR_VALUE
                if len(parts) >= 3:
                    cur_code = parts[1].upper()
                    denom_value = parts[2]
                    qty = val if val is not None else 0
                    if qty > 0:
                        denominations_breakdown.setdefault(cur_code, {})[denom_value] = qty

        cleaned_data['initial_balances'] = initial_balances
        cleaned_data['denominations_breakdown'] = denominations_breakdown

        # SCRUM-139: Validar que si hay descuadre, se proporcione justificación
        if self.has_discrepancy and not cleaned_data.get('adjustment_reason', '').strip():
            self.add_error(
                'adjustment_reason',
                "Se detectó un descuadre respecto al turno previo. "
                "Debe proporcionar una justificación formal del descuadre."
            )

        return cleaned_data

    def save(self, cashier: Any, keycloak_user_id: str = '') -> CashShift:
        """
        Invoca la capa de servicios para formalizar la apertura atómica del turno,
        incluyendo la creación de ajustes si hay descuadre (SCRUM-139).
        """
        cash_register = self.cleaned_data['cash_register']
        initial_balances = self.cleaned_data['initial_balances']
        opening_notes = self.cleaned_data.get('opening_notes', '')
        denominations_breakdown = self.cleaned_data.get('denominations_breakdown', {})
        adjustment_reason = self.cleaned_data.get('adjustment_reason', '')

        return CashService.open_shift(
            cash_register=cash_register,
            cashier=cashier,
            initial_balances=initial_balances,
            keycloak_user_id=keycloak_user_id,
            opening_notes=opening_notes,
            denominations_breakdown=denominations_breakdown if denominations_breakdown else None,
            adjustment_reason=adjustment_reason,
        )


class CashMovementForm(forms.Form):
    """
    Formulario para el registro manual de entradas o salidas de efectivo (RF-24).

    Utilizado para dotaciones extraordinarias de tesorería, retiros de remesas
    o ajustes autorizados durante la guardia del cajero.
    """

    movement_type = forms.ChoiceField(
        label="Tipo de Movimiento",
        choices=[
            (MovementType.MANUAL_DEPOSIT, "Aporte Manual / Dotación de Tesorería (+ Entrada)"),
            (MovementType.MANUAL_WITHDRAWAL, "Retiro Manual / Remesa a Tesorería (- Salida)"),
            (MovementType.SURPLUS_ADJUSTMENT, "Ajuste por Sobrante de Caja (+ Entrada)"),
            (MovementType.SHORTAGE_ADJUSTMENT, "Ajuste por Faltante de Caja (- Salida)"),
        ],
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    currency = forms.ModelChoiceField(
        queryset=Currency.objects.none(),
        empty_label="-- Seleccione Divisa --",
        label="Divisa / Moneda",
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    amount = forms.DecimalField(
        min_value=Decimal('0.0001'),
        max_digits=18,
        decimal_places=4,
        label="Importe del Movimiento",
        widget=forms.NumberInput(attrs={
            'class': 'form-input',
            'placeholder': '0.00',
            'step': 'any',
        }),
        help_text="Importe positivo del dinero que ingresa o egresa.",
    )
    concept = forms.CharField(
        max_length=255,
        label="Concepto / Motivo",
        widget=forms.TextInput(attrs={
            'class': 'form-input',
            'placeholder': 'Ej. Remesa de seguridad a boveda, fondo de cambio...',
        }),
    )
    receipt_number = forms.CharField(
        required=False,
        max_length=64,
        label="Nº de Recibo / Remito Interno (Opcional)",
        widget=forms.TextInput(attrs={
            'class': 'form-input',
            'placeholder': 'Ej. REM-2026-0042',
        }),
    )

    def __init__(self, shift: CashShift, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.shift = shift
        self.fields['currency'].queryset = Currency.objects.filter(is_active=True).order_by('code')

    def clean(self) -> Dict[str, Any]:
        cleaned_data = super().clean()
        if not self.shift.is_open:
            raise ValidationError("No es posible registrar movimientos en un turno cerrado o arqueado.")

        m_type = cleaned_data.get('movement_type')
        currency = cleaned_data.get('currency')
        amount = cleaned_data.get('amount')

        if m_type and currency and amount:
            # Flujo de salida
            is_outflow = m_type in [MovementType.MANUAL_WITHDRAWAL, MovementType.SHORTAGE_ADJUSTMENT]
            if is_outflow:
                current_balance = self.shift.calculate_current_balance(currency.code)
                if current_balance < amount:
                    raise ValidationError({
                        'amount': (
                            f"Saldo insuficiente en caja para {currency.code}. "
                            f"Saldo actual disponible: {current_balance:,.2f}, Monto solicitado: {amount:,.2f}."
                        )
                    })

        return cleaned_data

    def save(self, cashier: Any, keycloak_user_id: str = '') -> CashMovement:
        """Registra el movimiento inmutable en el turno activo."""
        m_type = self.cleaned_data['movement_type']
        currency = self.cleaned_data['currency']
        amount = self.cleaned_data['amount']
        concept = self.cleaned_data['concept']
        receipt_number = self.cleaned_data.get('receipt_number', '')

        return CashService.register_movement(
            shift=self.shift,
            movement_type=m_type,
            currency=currency,
            amount=amount,
            concept=concept,
            cashier=cashier,
            receipt_number=receipt_number,
            keycloak_user_id=keycloak_user_id,
        )


class BlindReconciliationForm(forms.Form):
    """
    Formulario de Arqueo Ciego para el Cierre de Caja (RF-23).

    Protocolo de Arqueo Ciego:
    --------------------------
    A fin de garantizar imparcialidad, prevenir sesgos de redondeo o manipulación contable,
    el formulario no expone ni revela al cajero los saldos teóricos esperados del sistema.
    El operador debe efectuar el conteo físico independiente de los billetes y monedas en su gaveta
    e ingresar el importe exacto para cada divisa con actividad.

    Tras la confirmación, el sistema contrasta matemáticamente el conteo físico contra el balance contable
    calculado a partir del fondo inicial y los movimientos inmutables registrados, determinando
    exactamente cualquier sobrante o faltante.

    Conteo de billetes (SCRUM-140): para cada divisa con denominaciones activas
    (:class:`~apps.cash.inventory_models.CurrencyDenomination`) se agrega un campo ``denom_<id>``
    con la cantidad de piezas contadas; el total de la divisa se calcula a partir del desglose.
    Las divisas sin denominaciones configuradas se declaran por total (``counted_<CODIGO>``),
    que también se acepta como alternativa cuando no se envía desglose.
    """

    closing_notes = forms.CharField(
        required=False,
        label="Observaciones de Cierre y Arqueo",
        widget=forms.Textarea(attrs={
            'class': 'form-textarea',
            'rows': 3,
            'placeholder': 'Observaciones, justificación de anomalías o detalles del cierre...',
        }),
    )

    def __init__(self, shift: CashShift, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.shift = shift

        # Determinar el conjunto de divisas que tuvieron movimientos o fondo inicial
        currencies_seen = set(shift.initial_balances_json.keys())
        for code in shift.movements.values_list('currency__code', flat=True).distinct():
            currencies_seen.add(code)

        if not currencies_seen:
            # Fallback a monedas activas
            currencies_seen = set(Currency.objects.filter(is_active=True).values_list('code', flat=True))

        from .inventory_models import CurrencyDenomination

        self.reconciliation_currencies: List[Dict[str, Any]] = []
        self._denomination_fields: Dict[str, List[str]] = {}

        for code in sorted(currencies_seen):
            cur = Currency.objects.filter(code=code).first()
            symbol = cur.symbol if cur else '$'
            decimals = cur.decimals if (cur and cur.decimals is not None) else 2
            field_name = f"counted_{code}"

            denominations = list(
                CurrencyDenomination.objects.filter(currency__code=code, is_active=True).order_by('-value')
            ) if cur else []
            denom_rows = []
            for denom in denominations:
                denom_field = f"denom_{denom.pk}"
                self.fields[denom_field] = forms.IntegerField(
                    required=False,
                    min_value=0,
                    label=f"{code} {denom.value:,.2f}",
                    widget=forms.NumberInput(attrs={
                        'class': 'form-input blind-input denom-input',
                        'min': '0',
                        'step': '1',
                        'inputmode': 'numeric',
                        'autocomplete': 'off',
                        'placeholder': '0',
                        'data-value': f"{denom.value}",
                        'data-currency': code,
                    }),
                )
                self._denomination_fields.setdefault(code, []).append(denom_field)
                denom_rows.append({'denomination': denom, 'bound_field': self[denom_field]})

            self.fields[field_name] = forms.DecimalField(
                required=not denominations,
                min_value=Decimal('0.00'),
                max_digits=18,
                decimal_places=decimals,
                label=f"Total Físico Contado en {code} ({symbol})",
                widget=forms.NumberInput(attrs={
                    'class': 'form-input blind-input',
                    'placeholder': f"0.{'0' * decimals}",
                    'step': '1' if decimals == 0 else f"0.{'0' * (decimals - 1)}1",
                    'autocomplete': 'off',
                }),
                help_text=f"Total neto en billetes y monedas de {code} verificado físicamente.",
            )
            self.reconciliation_currencies.append({
                'code': code,
                'name': cur.name if cur else code,
                'symbol': symbol,
                'decimals': decimals,
                'field_name': field_name,
                'bound_field': self[field_name],
                'denominations': denom_rows,
            })

    def _uses_breakdown(self, code: str) -> bool:
        """Indica si el POST incluye el desglose de billetes de la divisa."""
        return any(
            str(self.data.get(name, '')).strip() != '' for name in self._denomination_fields.get(code, [])
        )

    def clean(self) -> Dict[str, Any]:
        cleaned_data = super().clean()
        if not self.shift.is_open:
            raise ValidationError("Este turno de caja ya se encuentra cerrado o arqueado.")

        # Desglose de billetes declarado → totales por divisa
        denomination_counts: Dict[int, int] = {}
        for code, names in self._denomination_fields.items():
            if not self._uses_breakdown(code):
                continue
            for name in names:
                denomination_counts[int(name[len('denom_'):])] = int(cleaned_data.get(name) or 0)
        breakdown_totals, breakdown = CashService.totalize_denomination_count(denomination_counts)

        counted_balances: Dict[str, Any] = {}
        for item in self.reconciliation_currencies:
            code = item['code']
            key = item['field_name']
            if self._uses_breakdown(code):
                counted_balances[code] = breakdown_totals.get(code, Decimal('0.00'))
                continue
            val = cleaned_data.get(key)
            if val is None:
                if key not in self.errors:
                    self.add_error(key, f"Declare el conteo físico de {code} (billetes o total).")
                continue
            if val < Decimal('0.00'):
                self.add_error(key, "El monto físico contado no puede ser negativo.")
            counted_balances[code] = val

        cleaned_data['counted_balances'] = counted_balances
        cleaned_data['denominations_breakdown'] = breakdown
        return cleaned_data

    def save(self, closed_by: Any) -> CashShift:
        """
        Ejecuta el cierre formal y arqueo ciego, calculando diferencias y actualizando el turno.
        """
        counted_balances = self.cleaned_data['counted_balances']
        closing_notes = self.cleaned_data.get('closing_notes', '')

        return CashService.close_shift(
            shift=self.shift,
            counted_balances=counted_balances,
            closed_by=closed_by,
            closing_notes=closing_notes,
            closing_denominations=self.cleaned_data.get('denominations_breakdown') or None,
        )

