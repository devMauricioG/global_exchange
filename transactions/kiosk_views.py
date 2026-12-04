"""
Vistas y endpoints para la terminal de autoservicio táctil /kiosk/ (SCRUM-121).

Provee:
1. `KioskHomeView`: Interfaz táctil dark-mode de alta legibilidad con selección rápida de divisas,
   cotizador en tiempo real con teclado numérico táctil en pantalla y temporizador de seguridad por inactividad.
2. `KioskQuoteApiView`: Endpoint para cálculo de cotizaciones instantáneas en vivo.
3. `KioskCustomerLookupApiView`: Validación express de clientes por RUC o Cédula de Identidad.
4. `KioskExpressRegisterApiView`: Registro express en 1 toque para clientes no preexistentes.
5. `KioskTransactApiView`: Formalización y liquidación express con emisión inmediata de KuDE.
"""

from decimal import Decimal, ROUND_HALF_UP
import json
import logging
from typing import Any, Dict, List, Optional, Tuple
import uuid

from django.core.exceptions import ValidationError
from django.db import transaction as db_transaction
from django.db.models import Q
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.csrf import ensure_csrf_cookie

from apps.cash.inventory_services import InventoryError
from apps.cash.models import CashMovement, CashRegister, CashShift, ShiftStatus
from apps.cash.services import CashError
from customers.models import Cliente, CustomerUserAssignment
from payments.models import EntidadFinanciera, PaymentMethod, ReceivingMethod
from rates.models import Currency, ExchangeRate, OperationLimit
from rates.services import OperationLimitValidationService, RateCalculationService
from .services import TransactionService
from .facturasegura_client import (
    FacturaSeguraClient,
    FacturaSeguraError,
    QuotaShieldExhaustedError,
    TestQuotaExhaustedError,
)
from .kiosk_cash_service import (
    DENOMINACIONES_PERMITIDAS,
    CannotDispenseExactChangeError,
    InsufficientTotemBalanceError,
    InvalidBillDenominationError,
    KioskCashError,
    KioskCashService,
)
from .kude_service import KudeService
from .models import (
    ElectronicInvoice,
    FacturaSeguraConfig,
    KioskCashOperation,
    KioskTotem,
    Transaction,
)

logger = logging.getLogger(__name__)


def _get_primary_customer_assignment(cliente: Cliente) -> Optional[CustomerUserAssignment]:
    """Obtiene la asignación activa principal (o más reciente) en CustomerUserAssignment para un cliente."""
    return (
        CustomerUserAssignment.objects.filter(
            customer=cliente,
            is_active=True,
            user__is_active=True,
        )
        .select_related('user')
        .order_by('-is_primary_representative', '-assigned_at')
        .first()
    )


def _resolve_kiosk_transaction_user(request: HttpRequest, cliente: Cliente) -> Optional[Any]:
    """
    Resuelve el usuario Django a asociar en ``Transaction.usuario`` para una operación de Kiosco (SCRUM-138).

    Prioridad:
    1. Si el usuario autenticado tiene asignación activa con ``cliente`` en ``CustomerUserAssignment``, se usa ese usuario.
    2. Si ``cliente`` tiene una relación activa en ``CustomerUserAssignment``, se popula con ese usuario vinculado.
    3. Si no hay asignación y hay usuario autenticado (ej. operador), se usa ``request.user``; si es anónimo, ``None``.
    """
    if request.user.is_authenticated:
        own_assignment = (
            CustomerUserAssignment.objects.filter(
                customer=cliente,
                user=request.user,
                is_active=True,
                user__is_active=True,
            )
            .select_related('user')
            .first()
        )
        if own_assignment:
            return own_assignment.user

    linked_assignment = _get_primary_customer_assignment(cliente)
    if linked_assignment:
        return linked_assignment.user

    if request.user.is_authenticated:
        return request.user
    return None


def get_or_create_kiosk_methods(cliente: Cliente) -> tuple[PaymentMethod, ReceivingMethod]:
    """
    Garantiza que el cliente cuente con medios de pago y acreditación de tipo Efectivo / Caja
    para operar en terminales táctiles de autoservicio (Kiosk).
    """
    entidad, _ = EntidadFinanciera.objects.get_or_create(
        nombre='Caja Kiosco Central',
        defaults={'tipo': EntidadFinanciera.TipoEntidad.BANCO, 'activo': True, 'orden': 99}
    )

    # Medio de pago en efectivo
    medio_pago = PaymentMethod.objects.filter(
        cliente=cliente,
        tipo_medio=PaymentMethod.TipoMedio.EFECTIVO,
        activo=True
    ).first()
    if not medio_pago:
        medio_pago = PaymentMethod.objects.create(
            cliente=cliente,
            tipo_medio=PaymentMethod.TipoMedio.EFECTIVO,
            entidad_bancaria=entidad,
            numero_cuenta='VENTANILLA-KIOSK',
            titular=cliente.nombre,
            documento_titular=cliente.documento_ruc,
            es_predeterminado=False,
            activo=True,
        )

    # Medio de acreditación
    medio_acred = ReceivingMethod.objects.filter(
        cliente=cliente,
        activo=True
    ).first()
    if not medio_acred:
        medio_acred = ReceivingMethod.objects.create(
            cliente=cliente,
            entidad_bancaria=entidad,
            tipo_cuenta=ReceivingMethod.TipoCuenta.AHORRO,
            numero_cuenta='VENTANILLA-KIOSK',
            titular=cliente.nombre,
            documento_titular=cliente.documento_ruc,
            es_predeterminado=False,
            activo=True,
        )

    return medio_pago, medio_acred


class KioskQuoteResolver:
    """
    Motor de resolución de cotizaciones directas y cruzadas multidivisa para Kiosco (SCRUM-136).

    Soporta:
    - Pares directos (``source -> target`` o inverso ``target -> source``).
    - Cotizaciones cruzadas vía moneda pivote (priorizando ``PYG`` y evaluando cualquier
      divisa intermedia activa como ``USD`` o ``EUR`` cuando no exista tasa directa).
    - Modo de entrada por monto origen (``amount_mode='source'``) o destino (``amount_mode='target'``).
    - Compatibilidad completa con el contrato legado ``currency`` + ``operation_type`` ('BUY'/'SELL').
    """

    RATE_QUANTIZE = Decimal('0.000001')

    @classmethod
    def _quantize_for_currency(cls, currency: Currency) -> Decimal:
        places = min(int(getattr(currency, 'decimals', 2) or 0), 2)
        return Decimal('10') ** -places

    @classmethod
    def _effective_leg_rates(cls, rate: ExchangeRate, spread_discount_pct: Decimal) -> Tuple[Decimal, Decimal]:
        """Retorna ``(effective_buy, effective_sell)`` aplicando bonificación de spread por segmento."""
        buy_rate = rate.buy_rate
        sell_rate = rate.sell_rate
        spread = rate.spread
        if spread_discount_pct > Decimal('0.00'):
            effective_spread = (spread * (Decimal('1.00') - (spread_discount_pct / Decimal('100.00')))).quantize(
                cls.RATE_QUANTIZE, rounding=ROUND_HALF_UP
            )
            half_benefit = ((spread - effective_spread) / Decimal('2.00')).quantize(
                cls.RATE_QUANTIZE, rounding=ROUND_HALF_UP
            )
            eff_buy = min(sell_rate, (buy_rate + half_benefit).quantize(cls.RATE_QUANTIZE, rounding=ROUND_HALF_UP))
            eff_sell = max(buy_rate, (sell_rate - half_benefit).quantize(cls.RATE_QUANTIZE, rounding=ROUND_HALF_UP))
        else:
            eff_buy = buy_rate.quantize(cls.RATE_QUANTIZE, rounding=ROUND_HALF_UP)
            eff_sell = sell_rate.quantize(cls.RATE_QUANTIZE, rounding=ROUND_HALF_UP)
        return eff_buy, eff_sell

    @classmethod
    def _resolve_pivot_leg(
        cls,
        curr: Currency,
        pivot: Currency,
        direction: str,
        spread_discount_pct: Decimal,
    ) -> Optional[Dict[str, Any]]:
        """
        Resuelve una pierna de conversión respecto a la moneda pivote.

        :param direction: ``'to_pivot'`` (cliente vende ``curr``, recibe ``pivot``) o
                          ``'from_pivot'`` (cliente entrega ``pivot``, compra ``curr``).
        :return: Diccionario con ``rate_obj``, ``official_pivot_per_curr`` y ``effective_pivot_per_curr``,
                 o ``None`` si no existe tasa activa entre ``curr`` y ``pivot``.
        """
        direct = RateCalculationService.get_latest_exchange_rate(curr, pivot)
        if direct:
            eff_buy, eff_sell = cls._effective_leg_rates(direct, spread_discount_pct)
            if direction == 'to_pivot':
                return {
                    'rate_obj': direct,
                    'official_pivot_per_curr': direct.buy_rate,
                    'effective_pivot_per_curr': eff_buy,
                    'display_label': f"1 {curr.code} = {eff_buy} {pivot.code}",
                }
            return {
                'rate_obj': direct,
                'official_pivot_per_curr': direct.sell_rate,
                'effective_pivot_per_curr': eff_sell,
                'display_label': f"1 {curr.code} = {eff_sell} {pivot.code}",
            }

        inverse = RateCalculationService.get_latest_exchange_rate(pivot, curr)
        if inverse:
            eff_buy, eff_sell = cls._effective_leg_rates(inverse, spread_discount_pct)
            if direction == 'to_pivot' and eff_sell > Decimal('0'):
                off_val = (Decimal('1') / inverse.sell_rate).quantize(cls.RATE_QUANTIZE, rounding=ROUND_HALF_UP)
                eff_val = (Decimal('1') / eff_sell).quantize(cls.RATE_QUANTIZE, rounding=ROUND_HALF_UP)
                return {
                    'rate_obj': inverse,
                    'official_pivot_per_curr': off_val,
                    'effective_pivot_per_curr': eff_val,
                    'display_label': f"1 {curr.code} = {eff_val} {pivot.code}",
                }
            if direction == 'from_pivot' and eff_buy > Decimal('0'):
                off_val = (Decimal('1') / inverse.buy_rate).quantize(cls.RATE_QUANTIZE, rounding=ROUND_HALF_UP)
                eff_val = (Decimal('1') / eff_buy).quantize(cls.RATE_QUANTIZE, rounding=ROUND_HALF_UP)
                return {
                    'rate_obj': inverse,
                    'official_pivot_per_curr': off_val,
                    'effective_pivot_per_curr': eff_val,
                    'display_label': f"1 {curr.code} = {eff_val} {pivot.code}",
                }
        return None

    @classmethod
    def _format_limits(cls, limits_data: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        limits_data = limits_data or {}
        return {
            'is_valid': limits_data.get('is_valid', True),
            'errors': limits_data.get('errors', []),
            'warnings': limits_data.get('warnings', []),
            'min_amount': str(limits_data.get('monto_minimo', '0.00')),
            'max_amount': str(limits_data.get('monto_maximo', '0.00')),
        }

    @classmethod
    def calculate(
        cls,
        *,
        source_code: Optional[str] = None,
        target_code: Optional[str] = None,
        legacy_currency_code: Optional[str] = None,
        op_type: str = 'BUY',
        amount: Decimal = Decimal('100'),
        amount_mode: Optional[str] = None,
        cliente: Optional[Cliente] = None,
        raise_on_limit_violation: bool = False,
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str], int]:
        """
        Calcula la cotización directa o cruzada entre cualquier divisa origen y destino activa.

        Retorna ``(payload, error_message, http_status)``.
        """
        if amount <= Decimal('0'):
            return None, 'El monto debe ser estrictamente positivo.', 400

        op_norm = (op_type or 'BUY').upper().strip()
        if op_norm not in ('BUY', 'SELL'):
            op_norm = 'BUY'

        dynamic_mode = bool(source_code and target_code)
        if dynamic_mode:
            src_code = source_code.upper().strip()
            tgt_code = target_code.upper().strip()
            mode = (amount_mode or 'source').lower().strip()
            if mode not in ('source', 'target'):
                mode = 'source'
        else:
            foreign_code = (legacy_currency_code or 'USD').upper().strip()
            if op_norm == 'BUY':
                src_code = 'PYG'
                tgt_code = foreign_code
                mode = 'target' if amount_mode is None else amount_mode.lower().strip()
            else:
                src_code = foreign_code
                tgt_code = 'PYG'
                mode = 'source' if amount_mode is None else amount_mode.lower().strip()

        if src_code == tgt_code:
            return None, 'La divisa origen y la divisa destino deben ser distintas.', 400

        source_curr = Currency.objects.filter(code=src_code, is_active=True).first()
        if not source_curr:
            return None, f'La divisa origen {src_code} no existe o está inactiva.', 404

        target_curr = Currency.objects.filter(code=tgt_code, is_active=True).first()
        if not target_curr:
            return None, f'La divisa destino {tgt_code} no existe o está inactiva.', 404

        segment = cliente.segmentacion if cliente else Cliente.Segmentacion.MINORISTA
        commission_rule = RateCalculationService.get_commission_rule(cliente or segment)
        comm_pct = commission_rule.commission_percentage or Decimal('0.00')
        fixed_fee = commission_rule.fixed_fee or Decimal('0.00')
        spread_discount_pct = commission_rule.spread_discount_percentage or Decimal('0.00')

        src_quantize = cls._quantize_for_currency(source_curr)
        tgt_quantize = cls._quantize_for_currency(target_curr)

        direct_rate = RateCalculationService.get_latest_exchange_rate(source_curr, target_curr)
        inverse_rate = None if direct_rate else RateCalculationService.get_latest_exchange_rate(target_curr, source_curr)

        # ------------------------------------------------------------------
        # Caso 1: Tasa directa source -> target (cliente entrega source / SELL)
        # ------------------------------------------------------------------
        if direct_rate:
            if mode == 'source' and target_curr.code == 'PYG':
                quotation = RateCalculationService.calculate_quotation(
                    exchange_rate=direct_rate,
                    segment_or_customer=cliente or segment,
                    amount=amount,
                    operation_type='SELL',
                    is_source_base=True,
                    validate_limits=True,
                    raise_on_limit_violation=raise_on_limit_violation,
                )
                monto_origen = quotation['base_amount']
                monto_destino = quotation['net_target_amount']
                tasa_base = quotation['official_rate']
                tasa_neta = quotation['final_effective_rate']
                comision = quotation['total_commission']
                limits_data = quotation.get('limits', {})
            elif mode == 'source':
                # En pares extranjeros directos (ej. EUR -> USD), no aplicar fixed_fee pensado en PYG
                eff_buy, _ = cls._effective_leg_rates(direct_rate, spread_discount_pct)
                monto_origen = amount.quantize(src_quantize, rounding=ROUND_HALF_UP)
                gross_target = (monto_origen * eff_buy).quantize(tgt_quantize, rounding=ROUND_HALF_UP)
                comision = ((gross_target * comm_pct) / Decimal('100.00')).quantize(
                    tgt_quantize, rounding=ROUND_HALF_UP
                )
                monto_destino = max(Decimal('0.00'), gross_target - comision).quantize(
                    tgt_quantize, rounding=ROUND_HALF_UP
                )
                tasa_base = direct_rate.buy_rate.quantize(cls.RATE_QUANTIZE, rounding=ROUND_HALF_UP)
                tasa_neta = (
                    (monto_destino / monto_origen).quantize(cls.RATE_QUANTIZE, rounding=ROUND_HALF_UP)
                    if monto_origen > 0 else eff_buy
                )
                limits_data = OperationLimitValidationService.validate_operation_amount(
                    segment_or_customer=cliente or segment,
                    currency=source_curr,
                    amount=monto_origen,
                    cliente=cliente,
                    raise_exception=raise_on_limit_violation,
                )
            else:
                eff_buy, _ = cls._effective_leg_rates(direct_rate, spread_discount_pct)
                applied_fixed = fixed_fee if target_curr.code == 'PYG' else Decimal('0.00')
                denom = Decimal('1.00') - (comm_pct / Decimal('100.00'))
                if denom <= Decimal('0'):
                    return None, 'Configuración de comisión porcentual inválida.', 400
                monto_destino = amount.quantize(tgt_quantize, rounding=ROUND_HALF_UP)
                gross_target = ((monto_destino + applied_fixed) / denom).quantize(tgt_quantize, rounding=ROUND_HALF_UP)
                monto_origen = (gross_target / eff_buy).quantize(src_quantize, rounding=ROUND_HALF_UP)
                comision = max(Decimal('0.00'), gross_target - monto_destino).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
                tasa_base = direct_rate.buy_rate.quantize(cls.RATE_QUANTIZE, rounding=ROUND_HALF_UP)
                tasa_neta = (
                    (monto_destino / monto_origen).quantize(cls.RATE_QUANTIZE, rounding=ROUND_HALF_UP)
                    if monto_origen > 0 else eff_buy
                )
                limits_data = OperationLimitValidationService.validate_operation_amount(
                    segment_or_customer=cliente or segment,
                    currency=source_curr,
                    amount=monto_origen,
                    cliente=cliente,
                    raise_exception=raise_on_limit_violation,
                )

            inverse_val = (
                (monto_origen / monto_destino).quantize(cls.RATE_QUANTIZE, rounding=ROUND_HALF_UP)
                if monto_destino > 0 else Decimal('0')
            )
            payload = {
                'success': True,
                'base_currency': direct_rate.base_currency.code,
                'base_symbol': direct_rate.base_currency.symbol,
                'target_currency': direct_rate.target_currency.code,
                'target_symbol': direct_rate.target_currency.symbol,
                'source_currency': source_curr.code,
                'source_name': source_curr.name,
                'source_symbol': source_curr.symbol,
                'source_decimals': source_curr.decimals,
                'target_currency_code': target_curr.code,
                'target_name': target_curr.name,
                'target_decimals': target_curr.decimals,
                'operation_type': 'SELL',
                'amount_mode': mode,
                'amount_input': str(amount),
                'buy_rate': str(direct_rate.buy_rate),
                'sell_rate': str(direct_rate.sell_rate),
                'tasa_base': str(tasa_base),
                'comision': str(comision),
                'comision_tx': comision.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP),
                'comision_currency': target_curr.code,
                'tasa_neta': str(tasa_neta),
                'cross_rate': str(tasa_neta),
                'inverse_rate': str(inverse_val),
                'rate_unit_label': f"1 {source_curr.code} = {tasa_neta} {target_curr.code}",
                'is_cross_rate': False,
                'pivot_currency': None,
                'rate_route': f"{source_curr.code} → {target_curr.code}",
                'legs': [],
                'monto_origen': str(monto_origen),
                'monto_destino': str(monto_destino),
                'moneda_origen': source_curr.code,
                'moneda_destino': target_curr.code,
                'segment': segment,
                'limits': cls._format_limits(limits_data),
                # Campos internos para persistencia de Transaction
                '_tx_tipo_operacion': Transaction.TipoOperacion.VENTA,
                '_tx_base_currency': source_curr,
                '_tx_target_currency': target_curr,
                '_tx_exchange_rate': direct_rate,
                '_source_curr': source_curr,
                '_target_curr': target_curr,
                '_monto_origen_dec': monto_origen.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP),
                '_monto_destino_dec': monto_destino.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP),
                '_tasa_base_dec': Decimal(str(tasa_base)).quantize(cls.RATE_QUANTIZE, rounding=ROUND_HALF_UP),
                '_tasa_neta_dec': Decimal(str(tasa_neta)).quantize(cls.RATE_QUANTIZE, rounding=ROUND_HALF_UP),
                '_comision_dec': Decimal(str(comision)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP),
            }
            return payload, None, 200

        # ------------------------------------------------------------------
        # Caso 2: Tasa inversa target -> source (cliente entrega source / BUY)
        # ------------------------------------------------------------------
        if inverse_rate:
            if mode == 'target' and source_curr.code == 'PYG':
                quotation = RateCalculationService.calculate_quotation(
                    exchange_rate=inverse_rate,
                    segment_or_customer=cliente or segment,
                    amount=amount,
                    operation_type='BUY',
                    is_source_base=True,
                    validate_limits=True,
                    raise_on_limit_violation=raise_on_limit_violation,
                )
                monto_origen = quotation['net_target_amount']
                monto_destino = quotation['base_amount']
                tasa_base = quotation['official_rate']
                tasa_neta = quotation['final_effective_rate']
                comision = quotation['total_commission']
                limits_data = quotation.get('limits', {})
            elif mode == 'target':
                # En pares extranjeros inversos (ej. USD -> EUR), no aplicar fixed_fee pensado en PYG
                _, eff_sell = cls._effective_leg_rates(inverse_rate, spread_discount_pct)
                monto_destino = amount.quantize(tgt_quantize, rounding=ROUND_HALF_UP)
                gross_source = (monto_destino * eff_sell).quantize(src_quantize, rounding=ROUND_HALF_UP)
                comision = ((gross_source * comm_pct) / Decimal('100.00')).quantize(
                    src_quantize, rounding=ROUND_HALF_UP
                )
                monto_origen = (gross_source + comision).quantize(src_quantize, rounding=ROUND_HALF_UP)
                tasa_base = inverse_rate.sell_rate.quantize(cls.RATE_QUANTIZE, rounding=ROUND_HALF_UP)
                tasa_neta = (
                    (monto_origen / monto_destino).quantize(cls.RATE_QUANTIZE, rounding=ROUND_HALF_UP)
                    if monto_destino > 0 else eff_sell
                )
                limits_data = OperationLimitValidationService.validate_operation_amount(
                    segment_or_customer=cliente or segment,
                    currency=target_curr,
                    amount=monto_destino,
                    cliente=cliente,
                    raise_exception=raise_on_limit_violation,
                )
            else:
                _, eff_sell = cls._effective_leg_rates(inverse_rate, spread_discount_pct)
                applied_fixed = fixed_fee if source_curr.code == 'PYG' else Decimal('0.00')
                monto_origen = amount.quantize(src_quantize, rounding=ROUND_HALF_UP)
                net_after_fixed = max(Decimal('0.00'), monto_origen - applied_fixed)
                gross_source = (net_after_fixed / (Decimal('1.00') + (comm_pct / Decimal('100.00')))).quantize(
                    src_quantize, rounding=ROUND_HALF_UP
                )
                comision = max(Decimal('0.00'), monto_origen - gross_source).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
                monto_destino = (gross_source / eff_sell).quantize(tgt_quantize, rounding=ROUND_HALF_UP)
                tasa_base = inverse_rate.sell_rate.quantize(cls.RATE_QUANTIZE, rounding=ROUND_HALF_UP)
                tasa_neta = (
                    (monto_origen / monto_destino).quantize(cls.RATE_QUANTIZE, rounding=ROUND_HALF_UP)
                    if monto_destino > 0 else eff_sell
                )
                limits_data = OperationLimitValidationService.validate_operation_amount(
                    segment_or_customer=cliente or segment,
                    currency=target_curr,
                    amount=monto_destino,
                    cliente=cliente,
                    raise_exception=raise_on_limit_violation,
                )

            cross_val = (
                (monto_destino / monto_origen).quantize(cls.RATE_QUANTIZE, rounding=ROUND_HALF_UP)
                if monto_origen > 0 else Decimal('0')
            )
            payload = {
                'success': True,
                'base_currency': inverse_rate.base_currency.code,
                'base_symbol': inverse_rate.base_currency.symbol,
                'target_currency': inverse_rate.target_currency.code,
                'target_symbol': inverse_rate.target_currency.symbol,
                'source_currency': source_curr.code,
                'source_name': source_curr.name,
                'source_symbol': source_curr.symbol,
                'source_decimals': source_curr.decimals,
                'target_currency_code': target_curr.code,
                'target_name': target_curr.name,
                'target_decimals': target_curr.decimals,
                'operation_type': 'BUY',
                'amount_mode': mode,
                'amount_input': str(amount),
                'buy_rate': str(inverse_rate.buy_rate),
                'sell_rate': str(inverse_rate.sell_rate),
                'tasa_base': str(tasa_base),
                'comision': str(comision),
                'comision_tx': comision.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP),
                'comision_currency': source_curr.code,
                'tasa_neta': str(tasa_neta),
                'cross_rate': str(cross_val),
                'inverse_rate': str(tasa_neta),
                'rate_unit_label': f"1 {target_curr.code} = {tasa_neta} {source_curr.code}",
                'is_cross_rate': False,
                'pivot_currency': None,
                'rate_route': f"{source_curr.code} → {target_curr.code}",
                'legs': [],
                'monto_origen': str(monto_origen),
                'monto_destino': str(monto_destino),
                'moneda_origen': source_curr.code,
                'moneda_destino': target_curr.code,
                'segment': segment,
                'limits': cls._format_limits(limits_data),
                '_tx_tipo_operacion': Transaction.TipoOperacion.COMPRA,
                '_tx_base_currency': target_curr,
                '_tx_target_currency': source_curr,
                '_tx_exchange_rate': inverse_rate,
                '_source_curr': source_curr,
                '_target_curr': target_curr,
                '_monto_origen_dec': monto_origen.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP),
                '_monto_destino_dec': monto_destino.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP),
                '_tasa_base_dec': Decimal(str(tasa_base)).quantize(cls.RATE_QUANTIZE, rounding=ROUND_HALF_UP),
                '_tasa_neta_dec': Decimal(str(tasa_neta)).quantize(cls.RATE_QUANTIZE, rounding=ROUND_HALF_UP),
                '_comision_dec': Decimal(str(comision)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP),
            }
            return payload, None, 200

        # ------------------------------------------------------------------
        # Caso 3: Cotización Cruzada (Cross-Rate) vía Moneda Pivote
        # ------------------------------------------------------------------
        active_pivots = list(Currency.objects.filter(is_active=True).exclude(code__in=[src_code, tgt_code]))
        # Priorizar PYG como pivote natural en Paraguay, luego USD/EUR, luego el resto
        pivot_priority = {'PYG': 0, 'USD': 1, 'EUR': 2}
        active_pivots.sort(key=lambda c: (pivot_priority.get(c.code, 99), c.code))

        chosen_pivot = None
        leg1 = None
        leg2 = None
        for pivot_curr in active_pivots:
            l1 = cls._resolve_pivot_leg(source_curr, pivot_curr, 'to_pivot', spread_discount_pct)
            l2 = cls._resolve_pivot_leg(target_curr, pivot_curr, 'from_pivot', spread_discount_pct) if l1 else None
            if l1 and l2:
                chosen_pivot = pivot_curr
                leg1 = l1
                leg2 = l2
                break

        if not chosen_pivot or not leg1 or not leg2:
            return (
                None,
                f'No existe cotización vigente ni ruta de cambio cruzado disponible para {src_code}/{tgt_code}.',
                404,
            )

        off_src_to_piv = leg1['official_pivot_per_curr']
        eff_src_to_piv = leg1['effective_pivot_per_curr']
        off_tgt_per_piv = leg2['official_pivot_per_curr']
        eff_tgt_per_piv = leg2['effective_pivot_per_curr']

        if off_tgt_per_piv <= Decimal('0') or eff_tgt_per_piv <= Decimal('0') or eff_src_to_piv <= Decimal('0'):
            return None, f'Las tasas vigentes para {src_code}/{tgt_code} no permiten conversión.', 400

        official_cross = (off_src_to_piv / off_tgt_per_piv).quantize(cls.RATE_QUANTIZE, rounding=ROUND_HALF_UP)
        eff_cross = (eff_src_to_piv / eff_tgt_per_piv).quantize(cls.RATE_QUANTIZE, rounding=ROUND_HALF_UP)

        applied_fixed_piv = fixed_fee if chosen_pivot.code == 'PYG' else Decimal('0.00')
        pivot_quantize = cls._quantize_for_currency(chosen_pivot)

        if mode == 'source':
            monto_origen = amount.quantize(src_quantize, rounding=ROUND_HALF_UP)
            pivot_gross = monto_origen * eff_src_to_piv
            comm_pivot = ((pivot_gross * comm_pct / Decimal('100.00')) + applied_fixed_piv).quantize(
                pivot_quantize, rounding=ROUND_HALF_UP
            )
            pivot_net = max(Decimal('0.00'), pivot_gross - comm_pivot)
            monto_destino = (pivot_net / eff_tgt_per_piv).quantize(tgt_quantize, rounding=ROUND_HALF_UP)
        else:
            monto_destino = amount.quantize(tgt_quantize, rounding=ROUND_HALF_UP)
            pivot_needed = monto_destino * eff_tgt_per_piv
            denom = Decimal('1.00') - (comm_pct / Decimal('100.00'))
            if denom <= Decimal('0'):
                return None, 'Configuración de comisión porcentual inválida.', 400
            pivot_gross = ((pivot_needed + applied_fixed_piv) / denom).quantize(pivot_quantize, rounding=ROUND_HALF_UP)
            comm_pivot = max(Decimal('0.00'), pivot_gross - pivot_needed).quantize(pivot_quantize, rounding=ROUND_HALF_UP)
            monto_origen = (pivot_gross / eff_src_to_piv).quantize(src_quantize, rounding=ROUND_HALF_UP)

        comision_destino = (comm_pivot / eff_tgt_per_piv).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        tasa_neta = (
            (monto_destino / monto_origen).quantize(cls.RATE_QUANTIZE, rounding=ROUND_HALF_UP)
            if monto_origen > 0 else eff_cross
        )
        inverse_val = (
            (monto_origen / monto_destino).quantize(cls.RATE_QUANTIZE, rounding=ROUND_HALF_UP)
            if monto_destino > 0 else Decimal('0')
        )

        limits_data = OperationLimitValidationService.validate_operation_amount(
            segment_or_customer=cliente or segment,
            currency=source_curr,
            amount=monto_origen,
            cliente=cliente,
            raise_exception=raise_on_limit_violation,
        )

        payload = {
            'success': True,
            'base_currency': source_curr.code,
            'base_symbol': source_curr.symbol,
            'target_currency': target_curr.code,
            'target_symbol': target_curr.symbol,
            'source_currency': source_curr.code,
            'source_name': source_curr.name,
            'source_symbol': source_curr.symbol,
            'source_decimals': source_curr.decimals,
            'target_currency_code': target_curr.code,
            'target_name': target_curr.name,
            'target_decimals': target_curr.decimals,
            'operation_type': 'CROSS',
            'amount_mode': mode,
            'amount_input': str(amount),
            'buy_rate': str(eff_cross),
            'sell_rate': str(official_cross),
            'tasa_base': str(official_cross),
            'comision': str(comm_pivot),
            'comision_tx': comision_destino,
            'comision_currency': chosen_pivot.code,
            'tasa_neta': str(tasa_neta),
            'cross_rate': str(tasa_neta),
            'inverse_rate': str(inverse_val),
            'rate_unit_label': f"1 {source_curr.code} = {tasa_neta} {target_curr.code}",
            'is_cross_rate': True,
            'pivot_currency': chosen_pivot.code,
            'rate_route': f"{source_curr.code} → {chosen_pivot.code} → {target_curr.code}",
            'legs': [
                {'from': source_curr.code, 'to': chosen_pivot.code, 'rate': str(eff_src_to_piv), 'label': leg1['display_label']},
                {'from': chosen_pivot.code, 'to': target_curr.code, 'rate': str(eff_tgt_per_piv), 'label': leg2['display_label']},
            ],
            'monto_origen': str(monto_origen),
            'monto_destino': str(monto_destino),
            'moneda_origen': source_curr.code,
            'moneda_destino': target_curr.code,
            'segment': segment,
            'limits': cls._format_limits(limits_data),
            '_tx_tipo_operacion': Transaction.TipoOperacion.VENTA,
            '_tx_base_currency': source_curr,
            '_tx_target_currency': target_curr,
            '_tx_exchange_rate': leg1['rate_obj'],
            '_source_curr': source_curr,
            '_target_curr': target_curr,
            '_monto_origen_dec': monto_origen.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP),
            '_monto_destino_dec': monto_destino.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP),
            '_tasa_base_dec': official_cross,
            '_tasa_neta_dec': tasa_neta,
            '_comision_dec': comision_destino,
        }
        return payload, None, 200


@method_decorator(ensure_csrf_cookie, name='dispatch')
class KioskHomeView(View):
    """
    Vista táctil simplificada /kiosk/ con layout dark-mode de alta legibilidad (SCRUM-121 / SCRUM-136).

    Características ergonómicas:
    - Paleta dark-mode de alto contraste (#0b0f19, #111827, #38bdf8, #10b981) óptima para terminales.
    - Selector dinámico multidivisa (cualquier moneda origen y destino activa) con botón de inversión (Swap).
    - Cotización cruzada automática vía divisa pivote (PYG u otra moneda puente) con actualización reactiva.
    - Teclado numérico táctil interactivo en pantalla con soporte decimal.
    - Temporizador de seguridad con cuenta regresiva por inactividad.
    """

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        # Divisa local de referencia
        pyg_currency = Currency.objects.filter(code='PYG', is_active=True).first()

        # Todas las divisas activas (para selector origen y destino dinámico)
        all_currencies_qs = Currency.objects.filter(is_active=True).order_by('code')

        # Divisas extranjeras activas (para tarjetas de referencia rápida contra PYG)
        foreign_currencies = all_currencies_qs.exclude(code='PYG')

        now = timezone.now()
        rates_data = []
        rate_map_pyg: Dict[str, Dict[str, str]] = {}

        for curr in foreign_currencies:
            rate = (
                ExchangeRate.objects.filter(
                    base_currency=curr,
                    target_currency__code='PYG',
                    is_active=True,
                    valid_from__lte=now,
                )
                .filter(Q(valid_to__isnull=True) | Q(valid_to__gte=now))
                .order_by('-valid_from', '-created_at')
                .first()
            )
            if rate:
                rates_data.append({
                    'currency': curr,
                    'buy_rate': rate.buy_rate,
                    'sell_rate': rate.sell_rate,
                    'spread': rate.spread,
                    'symbol': curr.symbol,
                    'rate_id': rate.id,
                })
                rate_map_pyg[curr.code] = {
                    'buy_rate': str(rate.buy_rate),
                    'sell_rate': str(rate.sell_rate),
                }

        # Catálogo serializado para el selector reactivo multidivisa en frontend
        currencies_catalog: List[Dict[str, Any]] = []
        for curr in all_currencies_qs:
            pyg_ref = rate_map_pyg.get(curr.code)
            currencies_catalog.append({
                'code': curr.code,
                'name': curr.name,
                'symbol': curr.symbol,
                'decimals': curr.decimals,
                'is_local': curr.code == 'PYG',
                'buy_rate_pyg': pyg_ref['buy_rate'] if pyg_ref else ('1' if curr.code == 'PYG' else None),
                'sell_rate_pyg': pyg_ref['sell_rate'] if pyg_ref else ('1' if curr.code == 'PYG' else None),
            })

        # Pares iniciales por defecto (PYG -> USD, o los dos primeros disponibles)
        codes_available = [c['code'] for c in currencies_catalog]
        if 'PYG' in codes_available and 'USD' in codes_available:
            default_source, default_target = 'PYG', 'USD'
        elif len(codes_available) >= 2:
            default_source, default_target = codes_available[0], codes_available[1]
        elif len(codes_available) == 1:
            default_source, default_target = codes_available[0], codes_available[0]
        else:
            default_source, default_target = 'PYG', 'USD'

        # Turnos de caja abiertos conectados al módulo Kiosco (SCRUM-137)
        has_cash_registers = CashRegister.objects.filter(is_active=True).exists()
        open_cash_shifts = list(
            CashShift.objects.filter(status=ShiftStatus.OPEN)
            .select_related('cash_register', 'cashier')
            .order_by('-opened_at')
        )
        active_cash_shift = None
        if open_cash_shifts:
            try:
                active_cash_shift = TransactionService.resolve_active_cash_shift(
                    cashier=request.user,
                    prefer_kiosk=True,
                )
            except CashError:
                active_cash_shift = open_cash_shifts[0]

        context = {
            'rates_data': rates_data,
            'all_currencies': currencies_catalog,
            'currencies_json': json.dumps(currencies_catalog),
            'default_source': default_source,
            'default_target': default_target,
            'pyg_currency': pyg_currency,
            'default_timeout_seconds': 90,
            'warning_timeout_seconds': 20,
            'current_time': now,
            'has_cash_registers': has_cash_registers,
            'open_cash_shifts': open_cash_shifts,
            'active_cash_shift': active_cash_shift,
        }
        return render(request, 'kiosk/kiosk_home.html', context)


class KioskQuoteApiView(View):
    """
    Endpoint AJAX/JSON para cotizaciones directas y cruzadas en tiempo real en el Kiosco (SCRUM-121 / SCRUM-136).
    """

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> JsonResponse:
        return self._handle_quote(request)

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> JsonResponse:
        return self._handle_quote(request)

    def _handle_quote(self, request: HttpRequest) -> JsonResponse:
        params = request.POST if request.method == 'POST' else request.GET
        source_code = params.get('source_currency') or params.get('from_currency') or params.get('moneda_origen')
        target_code = params.get('target_currency') or params.get('to_currency') or params.get('moneda_destino')
        legacy_currency = params.get('currency')
        amount_raw = params.get('amount') or '100'
        op_type = (params.get('operation_type') or 'BUY').upper().strip()
        amount_mode = params.get('amount_mode')
        customer_ruc = params.get('customer_ruc') or ''

        try:
            amount = Decimal(str(amount_raw))
        except Exception:
            return JsonResponse({'success': False, 'error': 'Formato numérico de monto inválido.'}, status=400)

        cliente = None
        if customer_ruc:
            cliente = Cliente.objects.filter(documento_ruc=customer_ruc.strip(), is_active=True).first()

        try:
            payload, err_msg, status_code = KioskQuoteResolver.calculate(
                source_code=source_code,
                target_code=target_code,
                legacy_currency_code=legacy_currency,
                op_type=op_type,
                amount=amount,
                amount_mode=amount_mode,
                cliente=cliente,
                raise_on_limit_violation=False,
            )
        except ValidationError as err:
            return JsonResponse({'success': False, 'error': str(err)}, status=400)

        if not payload:
            return JsonResponse({'success': False, 'error': err_msg or 'No se pudo cotizar.'}, status=status_code)

        # Excluir claves internas no serializables antes de responder JSON
        public_data = {k: v for k, v in payload.items() if not k.startswith('_')}
        return JsonResponse(public_data)


class KioskCustomerLookupApiView(View):
    """
    Endpoint para validación express de clientes por Cédula de Identidad o RUC en el Kiosco.
    """

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> JsonResponse:
        doc = (request.GET.get('doc') or request.GET.get('ruc') or request.GET.get('q') or '').strip()
        if not doc:
            return JsonResponse({'success': False, 'error': 'Debe ingresar un número de Cédula o RUC.'}, status=400)

        # Limpiar documento de puntos
        clean_doc = doc.replace('.', '').strip()

        # Buscar por coincidencia exacta o por inicio de RUC sin dígito verificador
        cliente = Cliente.objects.filter(documento_ruc__iexact=clean_doc, is_active=True).first()
        if not cliente and '-' not in clean_doc:
            cliente = Cliente.objects.filter(documento_ruc__startswith=f"{clean_doc}-", is_active=True).first()

        if cliente:
            linked_assignment = _get_primary_customer_assignment(cliente)
            return JsonResponse({
                'success': True,
                'found': True,
                'id': cliente.id,
                'nombre': cliente.nombre,
                'documento_ruc': cliente.documento_ruc,
                'correo': cliente.correo,
                'segmento': cliente.segmentacion,
                'segmento_display': cliente.get_segmentacion_display(),
                'has_linked_user': bool(linked_assignment),
                'linked_user_id': linked_assignment.user_id if linked_assignment else None,
                'linked_username': linked_assignment.user.username if linked_assignment else None,
            })

        return JsonResponse({
            'success': True,
            'found': False,
            'message': 'Cliente no registrado. Puede realizar un registro express rápido para continuar.'
        })


class KioskExpressRegisterApiView(View):
    """
    Endpoint para registro express de clientes en el Kiosco de autoservicio en un solo toque.
    """

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> JsonResponse:
        nombre = request.POST.get('nombre', '').strip()
        doc = request.POST.get('documento_ruc', '').strip().replace('.', '')
        correo = request.POST.get('correo', '').strip()
        telefono = request.POST.get('telefono', '').strip()

        if not nombre:
            return JsonResponse({'success': False, 'error': 'Debe ingresar su Nombre completo.'}, status=400)
        if not doc:
            return JsonResponse({'success': False, 'error': 'Debe ingresar su Documento / RUC.'}, status=400)

        # Si no ingresó correo, generar uno express para el kiosco
        if not correo:
            correo = f"cliente.{doc}@kiosk.globalexchange.com.py"

        # Verificar si ya existe
        cliente = Cliente.objects.filter(documento_ruc=doc).first()
        if cliente:
            return JsonResponse({
                'success': True,
                'id': cliente.id,
                'nombre': cliente.nombre,
                'documento_ruc': cliente.documento_ruc,
                'segmento': cliente.segmentacion,
                'segmento_display': cliente.get_segmentacion_display(),
                'message': 'Cliente preexistente recuperado.',
            })

        # Evitar colisión de correo
        if Cliente.objects.filter(correo=correo).exists():
            correo = f"kiosk.{doc}.{timezone.now().strftime('%H%M%S')}@globalexchange.com.py"

        cliente = Cliente.objects.create(
            nombre=nombre,
            documento_ruc=doc,
            correo=correo,
            telefono=telefono or '0981000000',
            segmentacion=Cliente.Segmentacion.MINORISTA,
            is_active=True,
        )

        return JsonResponse({
            'success': True,
            'id': cliente.id,
            'nombre': cliente.nombre,
            'documento_ruc': cliente.documento_ruc,
            'segmento': cliente.segmentacion,
            'segmento_display': cliente.get_segmentacion_display(),
            'message': 'Registro express exitoso.',
        })


class KioskTransactApiView(View):
    """
    Endpoint para formalización y liquidación express de operaciones desde el Kiosco (SCRUM-121 / SCRUM-136).
    Soporta operaciones directas y cruzadas multidivisa, y emite inmediatamente la factura electrónica y su KuDE.
    """

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> JsonResponse:
        source_code = (
            request.POST.get('source_currency')
            or request.POST.get('from_currency')
            or request.POST.get('moneda_origen')
        )
        target_code = (
            request.POST.get('target_currency')
            or request.POST.get('to_currency')
            or request.POST.get('moneda_destino')
        )
        legacy_currency = request.POST.get('currency')
        amount_raw = request.POST.get('amount') or '100'
        op_type = (request.POST.get('operation_type') or 'BUY').upper().strip()
        amount_mode = request.POST.get('amount_mode')
        customer_id = request.POST.get('customer_id')
        customer_doc = request.POST.get('customer_ruc')

        try:
            amount = Decimal(str(amount_raw))
            if amount <= Decimal('0'):
                return JsonResponse({'success': False, 'error': 'El monto debe ser estrictamente positivo.'}, status=400)
        except Exception:
            return JsonResponse({'success': False, 'error': 'Monto inválido.'}, status=400)

        # Resolver cliente
        cliente = None
        if customer_id:
            cliente = Cliente.objects.filter(id=customer_id, is_active=True).first()
        if not cliente and customer_doc:
            cliente = Cliente.objects.filter(documento_ruc=customer_doc.strip(), is_active=True).first()

        if not cliente:
            return JsonResponse({'success': False, 'error': 'Debe validar o registrar un cliente antes de operar.'}, status=400)

        # Resolver cotización directa o cruzada
        try:
            quotation, err_msg, status_code = KioskQuoteResolver.calculate(
                source_code=source_code,
                target_code=target_code,
                legacy_currency_code=legacy_currency,
                op_type=op_type,
                amount=amount,
                amount_mode=amount_mode,
                cliente=cliente,
                raise_on_limit_violation=True,
            )
        except ValidationError as err:
            return JsonResponse({'success': False, 'error': str(err)}, status=400)

        if not quotation:
            return JsonResponse({'success': False, 'error': err_msg or 'No existe cotización disponible.'}, status=400 if status_code == 404 else status_code)

        monto_origen = quotation['_monto_origen_dec']
        monto_destino = quotation['_monto_destino_dec']
        if monto_origen <= Decimal('0') or monto_destino <= Decimal('0'):
            return JsonResponse({
                'success': False,
                'error': 'El monto ingresado resulta en un importe neto nulo tras comisiones operativas.',
            }, status=400)

        # Asegurar medios de pago / cobro para el cliente en el kiosco
        medio_pago, medio_acred = get_or_create_kiosk_methods(cliente)

        # Resolver turno de caja (CashShift / TurnoCaja) si está configurado o especificado (SCRUM-137)
        now = timezone.now()
        shift_param = (
            request.POST.get('shift_id')
            or request.POST.get('register_id')
            or request.POST.get('register_code')
        )
        bills_data = request.POST.get('bills')
        is_test = (
            request.POST.get('is_test', '').lower() in ('1', 'true') or
            request.GET.get('is_test', '').lower() in ('1', 'true')
        )

        # Parsear desglose de billetes si fue suministrado
        bills_input: Any = None
        bills_dict: Optional[Dict[str, int]] = None
        if bills_data:
            try:
                try:
                    bills_input = json.loads(bills_data)
                except Exception:
                    bills_input = [int(Decimal(x.strip())) for x in bills_data.split(',') if x.strip()]
                if isinstance(bills_input, dict):
                    bills_dict = {str(k): int(v) for k, v in bills_input.items() if int(v) > 0}
                elif isinstance(bills_input, list):
                    bills_dict = {}
                    for b in bills_input:
                        k = str(int(Decimal(str(b))))
                        bills_dict[k] = bills_dict.get(k, 0) + 1
            except Exception:
                return JsonResponse({'success': False, 'error': 'Formato de desglose de billetes inválido.'}, status=400)

        target_shift: Optional[CashShift] = None
        if shift_param:
            try:
                target_shift = TransactionService.resolve_active_cash_shift(
                    shift=shift_param,
                    cashier=request.user,
                    prefer_kiosk=True,
                )
            except CashError as err:
                return JsonResponse({'success': False, 'error': str(err)}, status=400)
        elif CashShift.objects.filter(status=ShiftStatus.OPEN).exists():
            try:
                target_shift = TransactionService.resolve_active_cash_shift(
                    cashier=request.user,
                    prefer_kiosk=True,
                )
            except CashError as err:
                return JsonResponse({'success': False, 'error': str(err)}, status=400)
        elif CashRegister.objects.filter(is_active=True).exists():
            return JsonResponse({
                'success': False,
                'error': 'No hay ningún turno de caja abierto para procesar operaciones en efectivo. Abra un turno en el Módulo de Caja.',
            }, status=400)

        # Pre-validación de saldo y denominaciones en TurnoCaja antes de persistir nada (SCRUM-137)
        if target_shift is not None:
            try:
                TransactionService.check_cash_shift_availability(
                    shift=target_shift,
                    currency_out=quotation['_target_curr'],
                    amount_out=monto_destino,
                    currency_in=quotation['_source_curr'],
                    amount_in=monto_origen,
                    denominations_in=bills_dict,
                    cashier=request.user,
                    prefer_kiosk=True,
                )
            except (CashError, InventoryError, ValidationError) as err:
                return JsonResponse({'success': False, 'error': str(err)}, status=400)

        totem = KioskCashService.get_or_create_default_totem()
        obs = 'Operación realizada y liquidada a través de terminal de autoservicio Kiosk.'
        if quotation.get('is_cross_rate'):
            obs = f"{obs} [Cotización Cruzada: {quotation.get('rate_route')}]"

        tx_user = _resolve_kiosk_transaction_user(request, cliente)
        ref_pago = f"KIOSK-POS-{now.strftime('%Y%m%d%H%M%S')}"
        cash_movements_count = 0

        try:
            with db_transaction.atomic():
                if target_shift is not None:
                    tx = Transaction(
                        cliente=cliente,
                        usuario=tx_user,
                        tipo_operacion=quotation['_tx_tipo_operacion'],
                        base_currency=quotation['_tx_base_currency'],
                        target_currency=quotation['_tx_target_currency'],
                        exchange_rate=quotation['_tx_exchange_rate'],
                        tasa_base=quotation['_tasa_base_dec'],
                        comision_segmento=quotation['_comision_dec'],
                        tasa_neta=quotation['_tasa_neta_dec'],
                        monto_origen=monto_origen,
                        monto_destino=monto_destino,
                        medio_pago_origen=medio_pago,
                        medio_acreditacion_destino=medio_acred,
                        estado=Transaction.Estado.PENDIENTE,
                        observaciones=obs,
                    )
                    tx.save()

                    shift_cashier = (
                        request.user
                        if (request.user.is_authenticated and target_shift.cashier_id == request.user.id)
                        else target_shift.cashier
                    )
                    tx = TransactionService.process_cash_payment(
                        transaction_obj=tx,
                        shift=target_shift,
                        cashier=shift_cashier,
                        usuario_operador=tx_user or shift_cashier,
                        fecha_pago=now,
                        concepto=obs,
                        denominations_in=bills_dict,
                        is_cash_in=True,
                        is_cash_out=True,
                        emitir_factura=False,
                        currency_in=quotation['_source_curr'],
                        currency_out=quotation['_target_curr'],
                        pasarela_pago='KIOSK_EFECTIVO',
                        referencia_externa=ref_pago,
                    )
                    cash_movements_count = CashMovement.objects.filter(transaction=tx).count()
                else:
                    tx = Transaction(
                        cliente=cliente,
                        usuario=tx_user,
                        tipo_operacion=quotation['_tx_tipo_operacion'],
                        base_currency=quotation['_tx_base_currency'],
                        target_currency=quotation['_tx_target_currency'],
                        exchange_rate=quotation['_tx_exchange_rate'],
                        tasa_base=quotation['_tasa_base_dec'],
                        comision_segmento=quotation['_comision_dec'],
                        tasa_neta=quotation['_tasa_neta_dec'],
                        monto_origen=monto_origen,
                        monto_destino=monto_destino,
                        medio_pago_origen=medio_pago,
                        medio_acreditacion_destino=medio_acred,
                        estado=Transaction.Estado.COMPLETADA,
                        fecha_pago=now,
                        referencia_externa_pago=ref_pago,
                        pasarela_pago='KIOSK_EFECTIVO',
                        observaciones=obs,
                    )
                    tx.save()

                # 1. Aceptación física de billetes en tótem (si aplica)
                accept_op = None
                try:
                    effective_bills = bills_input
                    if effective_bills is None:
                        int_origen = int(monto_origen)
                        allowed = DENOMINACIONES_PERMITIDAS.get(tx.moneda_origen.code, [])
                        if int_origen in allowed:
                            effective_bills = {int_origen: 1}

                    if effective_bills:
                        accept_op = KioskCashService.accept_cash(
                            totem=totem,
                            currency=tx.moneda_origen,
                            bills=effective_bills,
                            transaction=tx,
                        )
                except Exception as e:
                    logger.warning("Aceptación física de efectivo en Kiosco: %s", e)

                # 2. Dispensación física de billetes en tótem (si aplica)
                dispense_op = None
                try:
                    dispense_op = KioskCashService.dispense_cash(
                        totem=totem,
                        currency=tx.moneda_destino,
                        target_amount=monto_destino,
                        transaction=tx,
                    )
                except Exception as e:
                    logger.warning("Dispensación física de divisas en Kiosco: %s", e)

                # 3. Emisión resiliente de Factura Electrónica (SIFEN / MockInvoiceProvider + KuDE) (SCRUM-142)
                invoice_res = TransactionService.emit_invoice_for_transaction(tx, is_test=is_test)
                invoice = invoice_res.get('electronic_invoice') or invoice_res.get('factura_sifen')
                if invoice is None:
                    raise ValidationError('No se pudo generar el comprobante electrónico de la operación.')
        except (CashError, InventoryError, ValidationError) as err:
            return JsonResponse({'success': False, 'error': str(err)}, status=400)
        except Exception as err:
            logger.exception("Error inesperado al confirmar operación en Kiosco: %s", err)
            return JsonResponse({
                'success': False,
                'error': f'No se pudo completar la operación en Kiosco: {err}',
            }, status=500)

        data = {
            'success': True,
            'transaction_id': tx.id,
            'codigo_referencia': tx.codigo_referencia,
            'tipo_operacion': tx.get_tipo_operacion_display(),
            'moneda_origen': tx.moneda_origen.code,
            'monto_origen': str(tx.monto_origen),
            'moneda_destino': tx.moneda_destino.code,
            'monto_destino': str(tx.monto_destino),
            'tasa_neta': str(tx.tasa_neta),
            'is_cross_rate': quotation.get('is_cross_rate', False),
            'pivot_currency': quotation.get('pivot_currency'),
            'rate_route': quotation.get('rate_route'),
            'rate_unit_label': quotation.get('rate_unit_label'),
            'fecha': tx.created_at.strftime('%d/%m/%Y %H:%M:%S'),
            'usuario_id': tx.usuario_id,
            'usuario_username': tx.usuario.username if tx.usuario else None,
            'cash_shift_id': target_shift.id if target_shift else None,
            'cash_shift_number': target_shift.shift_number if target_shift else None,
            'cash_register_code': target_shift.cash_register.register_code if target_shift else None,
            'cash_movements_count': cash_movements_count,
            'cdc': invoice.cdc,
            'cdc_formatted': invoice.cdc_formatted,
            'numero_factura': invoice.numero_factura,
            'timbrado': invoice.timbrado,
            'estado_sifen': (
                getattr(invoice_res.get('factura_sifen'), 'estado_sifen', None)
                or getattr(invoice, 'estado', 'APROBADO')
            ),
            'en_contingencia': bool(invoice_res.get('en_contingencia', False)),
            'es_simulada': invoice_res.get('es_simulada', True),
            'invoice_fallback': invoice_res.get('used_fallback', False),
            'kude_view_url': reverse('transactions:kude', kwargs={'pk': tx.id}) + '?source=kiosk',
            'kude_pdf_url': reverse('transactions:kude_pdf', kwargs={'pk': tx.id}),
            'kude_xml_url': reverse('transactions:kude_xml', kwargs={'pk': tx.id}),
            'receipt_url': reverse('transactions:receipt', kwargs={'pk': tx.id}),
            'cash_accept_uuid': str(accept_op.uuid) if accept_op else None,
            'cash_dispense_uuid': str(dispense_op.uuid) if dispense_op else None,
            'cash_receipt_url': reverse('kiosk:cash_receipt', kwargs={'uuid': dispense_op.uuid}) if dispense_op else None,
            'dispense_breakdown': dispense_op.desglose_billetes if dispense_op else {},
        }
        return JsonResponse(data)


class KioskCashStatusApiView(View):
    """Endpoint API REST para consulta del estado e inventario físico de efectivo en el tótem (SCRUM-122)."""

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> JsonResponse:
        codigo = request.GET.get('totem', 'TOTEM-01')
        totem = KioskCashService.get_or_create_default_totem(codigo)
        inventory = KioskCashService.get_totem_inventory(totem)
        return JsonResponse({
            'success': True,
            'totem': inventory,
            'allowed_denominations': DENOMINACIONES_PERMITIDAS,
        })


class KioskCashAcceptApiView(View):
    """Endpoint para simular la aceptación física de billetes por el validador del tótem (SCRUM-122)."""

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> JsonResponse:
        currency_code = request.POST.get('currency', '').strip().upper()
        bills_raw = request.POST.get('bills', '')
        totem_code = request.POST.get('totem', 'TOTEM-01')

        if not currency_code or not bills_raw:
            return JsonResponse({'success': False, 'error': 'Debe especificar moneda y lista de billetes.'}, status=400)

        currency = Currency.objects.filter(code=currency_code, is_active=True).first()
        if not currency:
            return JsonResponse({'success': False, 'error': f'Moneda {currency_code} inexistente.'}, status=404)

        try:
            if bills_raw.startswith('{') or bills_raw.startswith('['):
                bills_data = json.loads(bills_raw)
            else:
                bills_data = [int(Decimal(x.strip())) for x in bills_raw.split(',') if x.strip()]
        except Exception as e:
            return JsonResponse({'success': False, 'error': f'Formato de billetes inválido: {e}'}, status=400)

        totem = KioskCashService.get_or_create_default_totem(totem_code)
        try:
            op = KioskCashService.accept_cash(totem=totem, currency=currency, bills=bills_data)
            receipt = KioskCashService.generate_cash_receipt(op)
            return JsonResponse({'success': True, 'operation': receipt})
        except KioskCashError as err:
            return JsonResponse({'success': False, 'error': str(err)}, status=400)


class KioskCashDispenseApiView(View):
    """Endpoint para simular la dispensación física de billetes desde los casetes del tótem (SCRUM-122)."""

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> JsonResponse:
        currency_code = request.POST.get('currency', '').strip().upper()
        amount_raw = request.POST.get('amount', '')
        totem_code = request.POST.get('totem', 'TOTEM-01')

        if not currency_code or not amount_raw:
            return JsonResponse({'success': False, 'error': 'Debe especificar moneda y monto a dispensar.'}, status=400)

        currency = Currency.objects.filter(code=currency_code, is_active=True).first()
        if not currency:
            return JsonResponse({'success': False, 'error': f'Moneda {currency_code} inexistente.'}, status=404)

        try:
            amount = Decimal(str(amount_raw))
        except Exception:
            return JsonResponse({'success': False, 'error': 'Monto inválido.'}, status=400)

        totem = KioskCashService.get_or_create_default_totem(totem_code)
        try:
            op = KioskCashService.dispense_cash(totem=totem, currency=currency, target_amount=amount)
            receipt = KioskCashService.generate_cash_receipt(op)
            return JsonResponse({'success': True, 'operation': receipt})
        except KioskCashError as err:
            return JsonResponse({'success': False, 'error': str(err)}, status=400)


class KioskCashReceiptApiView(View):
    """Endpoint REST para consulta pública de comprobantes de efectivo y código QR por UUID (SCRUM-122)."""

    def get(self, request: HttpRequest, uuid: uuid.UUID, *args: Any, **kwargs: Any) -> JsonResponse:
        op = get_object_or_404(KioskCashOperation, uuid=uuid)
        receipt = KioskCashService.generate_cash_receipt(op)
        return JsonResponse({'success': True, 'receipt': receipt})


class KioskCashReceiptView(View):
    """Vista web e imprimible del comprobante de efectivo en tótem con código QR (SCRUM-122)."""

    def get(self, request: HttpRequest, uuid: uuid.UUID, *args: Any, **kwargs: Any) -> HttpResponse:
        op = get_object_or_404(KioskCashOperation, uuid=uuid)
        receipt = KioskCashService.generate_cash_receipt(op)
        return render(request, 'kiosk/cash_receipt.html', {'receipt': receipt, 'operation': op})


class FacturaSeguraQuotaApiView(View):
    """Endpoint API REST para consulta del protocolo de cuota y reserva blindada de FacturaSegura (SCRUM-122)."""

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> JsonResponse:
        client = FacturaSeguraClient()
        quota_data = client.consultar_cuota()
        return JsonResponse({'success': True, 'quota': quota_data})

