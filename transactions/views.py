"""
Vistas para la aplicación de Transacciones Cambiarias (transactions).

Provee la interfaz web y endpoints de API JSON para el registro, confirmación,
consulta detallada y listado de transacciones cambiarias en Global Exchange.
"""

from decimal import Decimal, InvalidOperation
import json
import logging
from typing import Any, Dict

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import ValidationError
from django.http import Http404, HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from django.views.generic import DetailView, ListView, TemplateView
from django.db.models import Q
from django.utils.dateparse import parse_date
from django.utils import timezone
from authentication.permissions import ActiveCustomerRequiredMixin, RoleRequiredMixin, has_role
from customers.models import Cliente
from payments.models import PaymentMethod, ReceivingMethod
from rates.models import Currency
from rates.services import (
    QuoteFreezeService,
    RateCalculationService,
    get_active_customer,
)
from transactions.analytics import TransactionAnalyticsService
from transactions.forms import TransactionOrderForm
from transactions.models import Transaction
from transactions.services import TransactionService

logger = logging.getLogger(__name__)


class TransactionCreateView(ActiveCustomerRequiredMixin, View):
    """
    Vista GET para la pantalla de registro y selección de medios de pago/acreditación
    para una orden de compra o venta de divisas.
    """
    template_name = 'transactions/transaction_create.html'

    def get(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        cliente = get_active_customer(request)
        if not cliente:
            messages.error(request, 'No tenés una ficha de cliente activa vinculada para operar.')
            return redirect('rates:rate_calculator')

        token = request.GET.get('token', '').strip()
        base_code = request.GET.get('base', 'USD').strip().upper()
        target_code = request.GET.get('target', 'PYG').strip().upper()
        raw_amount = request.GET.get('amount', '100').strip()
        operation_type = request.GET.get('operation_type', 'BUY').strip().upper()
        is_source_base_str = request.GET.get('is_source_base', 'true').strip().lower()
        is_source_base = is_source_base_str in ('true', '1', 'yes')

        quote_data = None
        error_msg = None

        if token:
            # Flujo con cotización congelada
            is_valid, frozen, msg = QuoteFreezeService.validate_quote_token(request, token)
            if is_valid and frozen:
                quote_data = frozen.get('calculation')
            else:
                error_msg = f"La cotización congelada no es válida: {msg}"
        else:
            # Flujo con cotización en vivo
            try:
                amount = Decimal(raw_amount)
                quote_data = RateCalculationService.calculate_quotation_by_codes(
                    base_currency_code=base_code,
                    target_currency_code=target_code,
                    segment_or_customer=cliente,
                    amount=amount,
                    operation_type='BUY' if operation_type in ('BUY', 'COMPRA') else 'SELL',
                    is_source_base=is_source_base,
                )
            except Exception as exc:
                error_msg = f"No se pudo obtener la cotización: {exc}"

        if not quote_data:
            messages.error(request, error_msg or 'No se pudo cargar los datos de la cotización.')
            return redirect('rates:rate_calculator')

        # Buscar medios de pago predeterminados para inicializar el formulario
        # SCRUM-145: Excluir EFECTIVO — solo disponible en Kiosco presencial.
        default_payment = PaymentMethod.objects.filter(
            cliente=cliente, activo=True, es_predeterminado=True,
        ).exclude(tipo_medio=PaymentMethod.TipoMedio.EFECTIVO).first()
        default_receiving = ReceivingMethod.objects.filter(cliente=cliente, activo=True, es_predeterminado=True).first()

        initial_data = {
            'token_congelamiento': token,
            'base_currency_code': base_code,
            'target_currency_code': target_code,
            'amount': raw_amount,
            'operation_type': operation_type,
            'is_source_base': is_source_base,
        }
        if default_payment:
            initial_data['medio_pago_origen'] = default_payment.id
        if default_receiving:
            initial_data['medio_acreditacion_destino'] = default_receiving.id

        form = TransactionOrderForm(cliente=cliente, initial=initial_data)

        context = {
            'cliente': cliente,
            'form': form,
            'quote_data': quote_data,
            'token': token,
            'base_code': base_code,
            'target_code': target_code,
            'operation_type': operation_type,
        }
        return render(request, self.template_name, context)


class TransactionConfirmView(ActiveCustomerRequiredMixin, View):
    """
    Vista POST para procesar el formulario de confirmación de orden y crear
    la transacción en estado PENDIENTE.
    """
    template_name = 'transactions/transaction_create.html'

    def post(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        cliente = get_active_customer(request)
        if not cliente:
            messages.error(request, 'No se pudo verificar el cliente activo para esta transacción.')
            return redirect('rates:rate_calculator')

        form = TransactionOrderForm(request.POST, cliente=cliente)
        token = request.POST.get('token_congelamiento', '').strip()
        base_code = request.POST.get('base_currency_code', 'USD').strip().upper()
        target_code = request.POST.get('target_currency_code', 'PYG').strip().upper()
        raw_amount = request.POST.get('amount', '100').strip()
        operation_type = request.POST.get('operation_type', 'BUY').strip().upper()
        is_source_base_str = request.POST.get('is_source_base', 'true').strip().lower()
        is_source_base = is_source_base_str in ('true', '1', 'yes')

        if form.is_valid():
            medio_pago = form.cleaned_data['medio_pago_origen']
            medio_acreditacion = form.cleaned_data['medio_acreditacion_destino']
            observaciones = form.cleaned_data.get('observaciones', '')

            try:
                if token:
                    tx = TransactionService.create_order_from_frozen_quote(
                        request=request,
                        token=token,
                        medio_pago_id=medio_pago,
                        medio_acreditacion_id=medio_acreditacion,
                        cliente=cliente,
                        usuario=request.user,
                        observaciones=observaciones,
                    )
                else:
                    tx = TransactionService.create_order_from_live_quote(
                        request=request,
                        base_currency_code=base_code,
                        target_currency_code=target_code,
                        amount=Decimal(raw_amount) if raw_amount else Decimal('100'),
                        operation_type=operation_type,
                        is_source_base=is_source_base,
                        medio_pago_id=medio_pago,
                        medio_acreditacion_id=medio_acreditacion,
                        cliente=cliente,
                        usuario=request.user,
                        observaciones=observaciones,
                    )

                messages.success(
                    request,
                    f"¡Orden registrada exitosamente! Código de referencia: {tx.codigo_referencia}"
                )
                return redirect('transactions:detail', pk=tx.pk)

            except ValidationError as ve:
                for field, err_list in ve.message_dict.items() if hasattr(ve, 'message_dict') else [('__all__', ve.messages)]:
                    for err in err_list:
                        messages.error(request, f"Error en la orden: {err}")
            except Exception as exc:
                logger.exception("Error inesperado procesando confirmación de transacción")
                messages.error(request, f"No se pudo completar el registro de la orden: {exc}")

        # Si el formulario o el servicio devuelven error, recargar pantalla con los datos de cotización
        quote_data = None
        if token:
            _, frozen, _ = QuoteFreezeService.validate_quote_token(request, token)
            if frozen:
                quote_data = frozen.get('calculation')
        if not quote_data:
            try:
                quote_data = RateCalculationService.calculate_quotation_by_codes(
                    base_currency_code=base_code,
                    target_currency_code=target_code,
                    segment_or_customer=cliente,
                    amount=Decimal(raw_amount) if raw_amount else Decimal('100'),
                    operation_type='BUY' if operation_type in ('BUY', 'COMPRA') else 'SELL',
                    is_source_base=is_source_base,
                )
            except Exception:
                pass

        context = {
            'cliente': cliente,
            'form': form,
            'quote_data': quote_data,
            'token': token,
            'base_code': base_code,
            'target_code': target_code,
            'operation_type': operation_type,
        }
        return render(request, self.template_name, context)


class TransactionDetailView(LoginRequiredMixin, DetailView):
    """
    Vista para visualizar los detalles y el comprobante de una transacción.
    Verifica automáticamente si la cotización ha expirado antes de renderizar.
    """
    model = Transaction
    template_name = 'transactions/transaction_detail.html'
    context_object_name = 'transaction'

    def get_queryset(self):
        qs = super().get_queryset().select_related(
            'cliente', 'base_currency', 'target_currency',
            'medio_pago_origen', 'medio_acreditacion_destino',
            'usuario'
        )
        if self.request.user.is_staff or self.request.user.is_superuser or has_role(self.request.user, ['admin', 'operator']):
            return qs

        cliente = get_active_customer(self.request)
        visibility_filter = Q(usuario=self.request.user) | Q(
            cliente__assignments__user=self.request.user,
            cliente__assignments__is_active=True,
        )
        if cliente:
            visibility_filter |= Q(cliente=cliente)
        return qs.filter(visibility_filter).distinct()

    def get_object(self, queryset=None):
        obj = super().get_object(queryset=queryset)
        if obj and obj.estado == Transaction.Estado.PENDIENTE:
            TransactionService.check_and_cancel_single(obj)
        return obj

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        context = super().get_context_data(**kwargs)
        tx = self.object
        cliente = get_active_customer(self.request)

        is_expired = TransactionService.is_transaction_expired(tx)
        remaining_seconds = 0
        if tx.estado == Transaction.Estado.PENDIENTE and tx.created_at:
            from django.utils import timezone
            elapsed = (timezone.now() - tx.created_at).total_seconds()
            remaining_seconds = max(0, int(TransactionService.EXPIRATION_DURATION_SECONDS - elapsed))

        context['is_expired'] = is_expired
        context['remaining_seconds'] = remaining_seconds
        context['can_cancel'] = (
            tx.estado == Transaction.Estado.PENDIENTE and cliente and tx.cliente_id == cliente.id
        )
        context['can_pay'] = (
            tx.estado == Transaction.Estado.PENDIENTE and not is_expired and (
                self.request.user.is_staff or (cliente and tx.cliente_id == cliente.id)
            )
        )
        if self.request.GET.get('checkout') == 'success':
            context['stripe_success'] = True

        # Factura Electrónica SIFEN / KuDE (SCRUM-119)
        factura = getattr(tx, 'factura_sifen', None)
        if not factura:
            from apps.invoicing.models import FacturaElectronica
            factura = FacturaElectronica.objects.filter(transaction=tx).first()

        if not factura and tx.estado == Transaction.Estado.COMPLETADA:
            try:
                from apps.invoicing.providers import get_invoice_provider
                from apps.invoicing.services import InvoiceService
                provider = get_invoice_provider()
                resp = provider.emitir_factura(tx)
                factura, _ = InvoiceService.get_or_create_for_transaction(tx, resp)
            except Exception as e:
                import logging
                logging.getLogger(__name__).warning("No se pudo autogenerar FacturaElectronica para tx %s: %s", tx.pk, e)

        legacy_invoice = getattr(tx, 'factura_electronica', None)
        if not factura and legacy_invoice:
            factura = legacy_invoice

        context['factura'] = factura
        context['invoice'] = factura
        return context


class TransactionReceiptView(TransactionDetailView):
    """
    Vista optimizada para impresión / exportación del comprobante de liquidación cambiaria.
    """
    template_name = 'transactions/receipt.html'


class TransactionPaymentCheckoutView(LoginRequiredMixin, DetailView):
    """
    Vista web interactiva para el flujo de pago y conciliación bancaria de una transacción (SCRUM-95).

    Permite al cliente:

    1. Visualizar el resumen financiero y desglose de liquidación de la orden con temporizador de congelamiento.
    2. Iniciar el pago en línea con tarjeta internacional mediante redirección segura a Stripe Checkout.
    3. Visualizar los datos de la cuenta recaudadora SIPAP de Global Exchange e ingresar el código de comprobante
       o transferir directamente para conciliación bancaria automática.
    4. Probar en entornos de prueba con el simulador SIPAP asistido.
    """
    model = Transaction
    template_name = 'transactions/payment_checkout.html'
    context_object_name = 'transaction'

    def get_queryset(self):
        qs = super().get_queryset().select_related(
            'cliente', 'base_currency', 'target_currency',
            'medio_pago_origen', 'medio_acreditacion_destino',
            'usuario'
        )
        if self.request.user.is_staff or self.request.user.is_superuser or has_role(self.request.user, ['admin', 'operator']):
            return qs

        cliente = get_active_customer(self.request)
        visibility_filter = Q(usuario=self.request.user) | Q(
            cliente__assignments__user=self.request.user,
            cliente__assignments__is_active=True,
        )
        if cliente:
            visibility_filter |= Q(cliente=cliente)
        return qs.filter(visibility_filter).distinct()

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        if not request.user.is_authenticated:
            return self.handle_no_permission()

        try:
            tx = self.get_object()
        except Http404:
            messages.error(request, 'Transacción no encontrada o no posee permisos para acceder a ella.')
            return redirect('transactions:list')

        # Verificar si expiró
        if tx.estado == Transaction.Estado.PENDIENTE and TransactionService.is_transaction_expired(tx):
            TransactionService.check_and_cancel_single(tx)
            messages.error(
                request,
                f'El tiempo de congelamiento de la tasa para la orden {tx.codigo_referencia} ha expirado. '
                'La transacción fue cancelada automáticamente por seguridad.',
            )
            return redirect('transactions:detail', pk=tx.pk)

        # Si ya está completada
        if tx.estado == Transaction.Estado.COMPLETADA:
            messages.info(
                request,
                f'La transacción {tx.codigo_referencia} ya ha sido pagada y liquidada exitosamente.',
            )
            return redirect('transactions:detail', pk=tx.pk)

        # Si fue cancelada
        if tx.estado == Transaction.Estado.CANCELADA:
            messages.warning(
                request,
                f'La transacción {tx.codigo_referencia} se encuentra cancelada y no admite nuevos pagos.',
            )
            return redirect('transactions:detail', pk=tx.pk)

        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs: Any) -> Dict[str, Any]:
        context = super().get_context_data(**kwargs)
        tx = self.object

        from django.utils import timezone
        remaining_seconds = 0
        if tx.estado == Transaction.Estado.PENDIENTE and tx.created_at:
            elapsed = (timezone.now() - tx.created_at).total_seconds()
            remaining_seconds = max(0, int(TransactionService.EXPIRATION_DURATION_SECONDS - elapsed))

        collector_bank_info = {
            'banco': 'Banco Continental S.A.E.C.A. (Red SIPAP / BCP)',
            'cuenta': '00-24958170-02',
            'titular': 'Global Exchange S.A.',
            'ruc': '80045612-3',
            'concepto': tx.codigo_referencia,
        }

        context['remaining_seconds'] = remaining_seconds
        context['collector_bank_info'] = collector_bank_info
        context['stripe_available'] = True
        context['sipap_available'] = True
        return context

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        """
        Procesa la confirmación manual o simulación asistida de pago SIPAP desde el checkout.
        """
        tx = self.get_object()

        if TransactionService.is_transaction_expired(tx):
            TransactionService.check_and_cancel_single(tx)
            msg = 'La cotización de la transacción ha expirado. La orden fue cancelada.'
            if request.headers.get('x-requested-with') == 'XMLHttpRequest' or 'application/json' in request.headers.get('accept', ''):
                return JsonResponse({'success': False, 'error': msg}, status=400)
            messages.error(request, msg)
            return redirect('transactions:detail', pk=tx.pk)

        action = request.POST.get('action', 'confirm_sipap')

        if action == 'simulate_sipap':
            from payments.services import SipapService
            try:
                banco = request.POST.get('banco_origen') or 'Banco Itaú Paraguay S.A.'
                cuenta = request.POST.get('cuenta_origen') or '12345678'
                titular = request.POST.get('titular_origen') or tx.cliente.nombre
                documento = request.POST.get('documento_origen') or tx.cliente.documento_ruc

                record = SipapService.simulate_transfer(
                    monto=tx.monto_origen,
                    moneda=tx.moneda_origen.code,
                    banco_origen=banco,
                    cuenta_origen=cuenta,
                    titular_origen=titular,
                    documento_origen=documento,
                    transaction_obj=tx,
                    auto_confirm=False,
                )
                TransactionService.confirm_sipap_payment(
                    transaction_obj=tx,
                    codigo_transferencia=record.codigo_transferencia,
                    monto=tx.monto_origen,
                    moneda=tx.moneda_origen.code,
                    banco_origen=banco,
                    cuenta_origen=cuenta,
                    titular_origen=titular,
                )
                msg = f'¡Transferencia SIPAP {record.codigo_transferencia} simulada y conciliada exitosamente! Orden liquidada.'
                if request.headers.get('x-requested-with') == 'XMLHttpRequest' or 'application/json' in request.headers.get('accept', ''):
                    return JsonResponse({
                        'success': True,
                        'message': msg,
                        'redirect_url': reverse('transactions:detail', kwargs={'pk': tx.pk}),
                    })
                messages.success(request, msg)
                return redirect('transactions:detail', pk=tx.pk)
            except Exception as exc:
                err_msg = f'Error en simulación SIPAP: {str(exc)}'
                if request.headers.get('x-requested-with') == 'XMLHttpRequest' or 'application/json' in request.headers.get('accept', ''):
                    return JsonResponse({'success': False, 'error': err_msg}, status=400)
                messages.error(request, err_msg)
                return self.get(request, *args, **kwargs)

        # Confirmación de comprobante SIPAP ingresado por el cliente
        codigo_transferencia = request.POST.get('codigo_transferencia', '').strip()
        banco_origen = request.POST.get('banco_origen', '').strip()
        cuenta_origen = request.POST.get('cuenta_origen', '').strip()
        titular_origen = request.POST.get('titular_origen', '').strip()
        documento_origen = request.POST.get('documento_origen', '').strip()

        if not codigo_transferencia:
            err_msg = 'Por favor ingresá el código de comprobante o transferencia SIPAP.'
            if request.headers.get('x-requested-with') == 'XMLHttpRequest' or 'application/json' in request.headers.get('accept', ''):
                return JsonResponse({'success': False, 'error': err_msg}, status=400)
            messages.error(request, err_msg)
            return self.get(request, *args, **kwargs)

        try:
            TransactionService.confirm_sipap_payment(
                transaction_obj=tx,
                codigo_transferencia=codigo_transferencia,
                monto=tx.monto_origen,
                moneda=tx.moneda_origen.code,
                banco_origen=banco_origen,
                cuenta_origen=cuenta_origen,
                titular_origen=titular_origen,
            )
            msg = f'¡Transferencia SIPAP {codigo_transferencia} confirmada con éxito! La transacción {tx.codigo_referencia} ha sido liquidada.'
            if request.headers.get('x-requested-with') == 'XMLHttpRequest' or 'application/json' in request.headers.get('accept', ''):
                return JsonResponse({
                    'success': True,
                    'message': msg,
                    'redirect_url': reverse('transactions:detail', kwargs={'pk': tx.pk}),
                })
            messages.success(request, msg)
            return redirect('transactions:detail', pk=tx.pk)
        except ValidationError as ve:
            err_msg = str(ve.message if hasattr(ve, 'message') else ve)
            if request.headers.get('x-requested-with') == 'XMLHttpRequest' or 'application/json' in request.headers.get('accept', ''):
                return JsonResponse({'success': False, 'error': err_msg}, status=400)
            messages.error(request, f'No se pudo confirmar el pago SIPAP: {err_msg}')
            return self.get(request, *args, **kwargs)
        except Exception as exc:
            err_msg = f'Error al conciliar pago SIPAP: {str(exc)}'
            if request.headers.get('x-requested-with') == 'XMLHttpRequest' or 'application/json' in request.headers.get('accept', ''):
                return JsonResponse({'success': False, 'error': err_msg}, status=500)
            messages.error(request, err_msg)
            return self.get(request, *args, **kwargs)


def _get_user_transaction_visibility_filter(request: HttpRequest, cliente: Cliente | None) -> Q:
    """
    Construye el filtro de visibilidad de transacciones para un usuario autenticado (SCRUM-138).
    Incluye órdenes donde el usuario figura en ``tx.usuario``, clientes vinculados en
    ``CustomerUserAssignment`` y el cliente activo en sesión.
    """
    visibility_filter = Q(usuario=request.user) | Q(
        cliente__assignments__user=request.user,
        cliente__assignments__is_active=True,
    )
    if cliente:
        visibility_filter |= Q(cliente=cliente)
    return visibility_filter


class TransactionListView(LoginRequiredMixin, ListView):
    """
    Vista de listado de transacciones con filtros por estado y tipo de operación.
    """
    model = Transaction
    template_name = 'transactions/transaction_list.html'
    context_object_name = 'transactions'
    paginate_by = 15

    def get_queryset(self):
        # Ejecutar limpieza/cancelación automática de órdenes expiradas al consultar el listado
        TransactionService.cancel_expired_transactions()

        qs = Transaction.objects.select_related(
            'cliente', 'base_currency', 'target_currency', 'usuario'
        ).order_by('-created_at')

        if not (
            self.request.user.is_staff
            or self.request.user.is_superuser
            or has_role(self.request.user, ['admin', 'operator'])
        ):
            cliente = get_active_customer(self.request)
            visibility_filter = _get_user_transaction_visibility_filter(self.request, cliente)
            qs = qs.filter(visibility_filter).distinct()

        # Filtros opcionales por GET
        estado = self.request.GET.get('estado', '').strip().upper()
        if estado in dict(Transaction.Estado.choices):
            qs = qs.filter(estado=estado)

        tipo = self.request.GET.get('tipo', '').strip().upper()
        if tipo in dict(Transaction.TipoOperacion.choices):
            qs = qs.filter(tipo_operacion=tipo)

        fecha_desde = self.request.GET.get('fecha_desde', '').strip()
        if fecha_desde:
            parsed_date = parse_date(fecha_desde)
            if parsed_date:
                qs = qs.filter(created_at__date__gte=parsed_date)

        fecha_hasta = self.request.GET.get('fecha_hasta', '').strip()
        if fecha_hasta:
            parsed_date = parse_date(fecha_hasta)
            if parsed_date:
                qs = qs.filter(created_at__date__lte=parsed_date)

        moneda = self.request.GET.get('moneda', '').strip()
        if moneda:
            qs = qs.filter(Q(base_currency__code__iexact=moneda) | Q(target_currency__code__iexact=moneda))

        return qs

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        context = super().get_context_data(**kwargs)
        cliente = get_active_customer(self.request)

        base_qs = Transaction.objects.all()
        if not (
            self.request.user.is_staff
            or self.request.user.is_superuser
            or has_role(self.request.user, ['admin', 'operator'])
        ):
            visibility_filter = _get_user_transaction_visibility_filter(self.request, cliente)
            base_qs = base_qs.filter(visibility_filter).distinct()

        context['total_count'] = base_qs.count()
        context['pending_count'] = base_qs.filter(estado=Transaction.Estado.PENDIENTE).count()
        context['completed_count'] = base_qs.filter(estado=Transaction.Estado.COMPLETADA).count()
        context['cancelled_count'] = base_qs.filter(estado=Transaction.Estado.CANCELADA).count()
        context['selected_estado'] = self.request.GET.get('estado', '')
        context['selected_tipo'] = self.request.GET.get('tipo', '')
        context['selected_fecha_desde'] = self.request.GET.get('fecha_desde', '')
        context['selected_fecha_hasta'] = self.request.GET.get('fecha_hasta', '')
        context['selected_moneda'] = self.request.GET.get('moneda', '')
        context['currencies'] = Currency.objects.filter(is_active=True)
        context['cliente'] = cliente
        return context


class TransactionCancelView(ActiveCustomerRequiredMixin, View):
    """
    Vista POST para la anulación manual de una transacción pendiente por parte del cliente.
    """

    def post(self, request: HttpRequest, pk: int, *args, **kwargs) -> HttpResponse:
        cliente = get_active_customer(request)
        if not cliente:
            messages.error(request, 'No se pudo verificar el cliente activo para esta operación.')
            return redirect('transactions:list')

        motivo = request.POST.get('motivo', '').strip()

        try:
            tx = TransactionService.cancel_transaction_by_customer(
                transaction_id=pk,
                cliente=cliente,
                usuario=request.user,
                motivo=motivo,
            )
            messages.success(
                request,
                f"La transacción {tx.codigo_referencia} ha sido anulada exitosamente."
            )
            return redirect('transactions:detail', pk=tx.pk)

        except ValidationError as ve:
            for field, err_list in ve.message_dict.items() if hasattr(ve, 'message_dict') else [('__all__', ve.messages)]:
                for err in err_list:
                    messages.error(request, f"Error al cancelar la orden: {err}")
        except Exception as exc:
            logger.exception("Error inesperado al anular la transacción")
            messages.error(request, f"No se pudo cancelar la orden: {exc}")

        return redirect('transactions:detail', pk=pk)


@method_decorator(csrf_exempt, name='dispatch')
class TransactionCancelApiView(View):
    """
    Endpoint de API JSON para la anulación programática de transacciones pendientes.
    """

    def post(self, request: HttpRequest, pk: int, *args, **kwargs) -> JsonResponse:
        if not request.user.is_authenticated:
            return JsonResponse({'success': False, 'error': 'Usuario no autenticado.'}, status=401)

        cliente = get_active_customer(request)
        if not cliente:
            return JsonResponse({'success': False, 'error': 'No se encontró un cliente activo.'}, status=400)

        try:
            body_data = json.loads(request.body.decode('utf-8'))
        except Exception:
            body_data = request.POST.dict()

        motivo = body_data.get('motivo', '').strip()

        try:
            tx = TransactionService.cancel_transaction_by_customer(
                transaction_id=pk,
                cliente=cliente,
                usuario=request.user,
                motivo=motivo,
            )
            return JsonResponse({
                'success': True,
                'message': 'Transacción anulada exitosamente.',
                'transaction': {
                    'id': tx.id,
                    'codigo_referencia': tx.codigo_referencia,
                    'estado': tx.estado,
                    'observaciones': tx.observaciones,
                    'updated_at': tx.updated_at.isoformat(),
                }
            })

        except ValidationError as ve:
            errors_dict = ve.message_dict if hasattr(ve, 'message_dict') else {'detail': ve.messages}
            return JsonResponse({'success': False, 'errors': errors_dict}, status=400)
        except Exception as exc:
            logger.exception("Error en API de cancelación de transacción")
            return JsonResponse({'success': False, 'error': str(exc)}, status=500)


@method_decorator(csrf_exempt, name='dispatch')
class TransactionCreateApiView(View):
    """
    Endpoint de API JSON para la creación programática de transacciones cambiarias.
    """

    def post(self, request: HttpRequest, *args, **kwargs) -> JsonResponse:
        if not request.user.is_authenticated:
            return JsonResponse({'success': False, 'error': 'Usuario no autenticado.'}, status=401)

        cliente = get_active_customer(request)
        if not cliente:
            return JsonResponse({'success': False, 'error': 'No se encontró un cliente activo.'}, status=400)

        try:
            body_data = json.loads(request.body.decode('utf-8'))
        except Exception:
            body_data = request.POST.dict()

        token = body_data.get('token', '').strip()
        medio_pago_id = body_data.get('medio_pago_id')
        medio_acreditacion_id = body_data.get('medio_acreditacion_id')
        observaciones = body_data.get('observaciones', '')

        if not medio_pago_id or not medio_acreditacion_id:
            return JsonResponse({
                'success': False,
                'error': 'Se requieren medio_pago_id y medio_acreditacion_id.'
            }, status=400)

        # SCRUM-145: Rechazar medios de pago en EFECTIVO desde el canal web/API.
        try:
            pm = PaymentMethod.objects.get(pk=medio_pago_id, cliente=cliente)
            if pm.tipo_medio == PaymentMethod.TipoMedio.EFECTIVO:
                return JsonResponse({
                    'success': False,
                    'error': 'El pago en efectivo no está disponible en el canal web. '
                             'Acérquese a nuestro Kiosco de Autoservicio Presencial.'
                }, status=400)
        except PaymentMethod.DoesNotExist:
            pass  # Se deja que TransactionService valide la existencia

        try:
            if token:
                tx = TransactionService.create_order_from_frozen_quote(
                    request=request,
                    token=token,
                    medio_pago_id=medio_pago_id,
                    medio_acreditacion_id=medio_acreditacion_id,
                    cliente=cliente,
                    usuario=request.user,
                    observaciones=observaciones,
                )
            else:
                base_code = body_data.get('base_currency_code', 'USD')
                target_code = body_data.get('target_currency_code', 'PYG')
                amount = body_data.get('amount', 100)
                op_type = body_data.get('operation_type', 'BUY')
                is_source_base = body_data.get('is_source_base', True)

                tx = TransactionService.create_order_from_live_quote(
                    request=request,
                    base_currency_code=base_code,
                    target_currency_code=target_code,
                    amount=amount,
                    operation_type=op_type,
                    is_source_base=is_source_base,
                    medio_pago_id=medio_pago_id,
                    medio_acreditacion_id=medio_acreditacion_id,
                    cliente=cliente,
                    usuario=request.user,
                    observaciones=observaciones,
                )

            return JsonResponse({
                'success': True,
                'message': 'Transacción registrada con éxito.',
                'transaction': {
                    'id': tx.id,
                    'codigo_referencia': tx.codigo_referencia,
                    'estado': tx.estado,
                    'tipo_operacion': tx.tipo_operacion,
                    'monto_origen': float(tx.monto_origen),
                    'monto_destino': float(tx.monto_destino),
                    'moneda_origen': tx.moneda_origen.code,
                    'moneda_destino': tx.moneda_destino.code,
                    'tasa_neta': float(tx.tasa_neta),
                    'created_at': tx.created_at.isoformat(),
                }
            })

        except ValidationError as ve:
            errors_dict = ve.message_dict if hasattr(ve, 'message_dict') else {'detail': ve.messages}
            return JsonResponse({'success': False, 'errors': errors_dict}, status=400)
        except Exception as exc:
            logger.exception("Error en API de transacción")
            return JsonResponse({'success': False, 'error': str(exc)}, status=500)


# ==============================================================================
# REPORTES ANALÍTICOS Y RENTABILIDAD CAMBIARIA (SCRUM-151)
# ==============================================================================

class TransactionAnalyticsReportView(RoleRequiredMixin, TemplateView):
    """
    Vista de reporte analítico de volumen operado, margen de spread y comisiones
    por segmento con filtros temporales, de moneda y sucursal/caja (SCRUM-151).
    """
    allowed_roles = ('admin', 'operator')
    template_name = 'transactions/analytics_report.html'

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        context = super().get_context_data(**kwargs)
        report = TransactionAnalyticsService.get_analytics_report(self.request.GET)
        context.update(report)
        context['query_string'] = self.request.GET.urlencode()
        return context


class TransactionAnalyticsExportCsvView(RoleRequiredMixin, View):
    """
    Endpoint de descarga en formato CSV (UTF-8) del reporte analítico de rentabilidad (SCRUM-151).
    """
    allowed_roles = ('admin', 'operator')

    def get(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        report = TransactionAnalyticsService.get_analytics_report(request.GET)
        csv_content = TransactionAnalyticsService.export_csv(report)
        filename = f"reporte_rentabilidad_{timezone.localdate().strftime('%Y%m%d')}.csv"
        response = HttpResponse(csv_content, content_type='text/csv; charset=utf-8')
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        return response


class TransactionAnalyticsExportPdfView(RoleRequiredMixin, View):
    """
    Endpoint de descarga en formato PDF del reporte ejecutivo de rentabilidad (SCRUM-151).
    """
    allowed_roles = ('admin', 'operator')

    def get(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        report = TransactionAnalyticsService.get_analytics_report(request.GET)
        pdf_bytes = TransactionAnalyticsService.export_pdf(report)
        filename = f"reporte_rentabilidad_{timezone.localdate().strftime('%Y%m%d')}.pdf"
        response = HttpResponse(pdf_bytes, content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        return response


class TransactionAnalyticsApiView(View):
    """
    Endpoint JSON de inteligencia financiera con KPIs, desglose por segmento/par/sucursal
    y series temporales diarias para consumo analítico y del tablero Chart.js (SCRUM-151 / SCRUM-152).
    """

    def get(self, request: HttpRequest, *args, **kwargs) -> JsonResponse:
        if not request.user.is_authenticated:
            return JsonResponse({'success': False, 'error': 'Usuario no autenticado.'}, status=401)
        if not has_role(request.user, ('admin', 'operator')):
            return JsonResponse(
                {'success': False, 'error': 'No posee permisos para consultar reportes de rentabilidad.'},
                status=403,
            )

        report = TransactionAnalyticsService.get_analytics_report(request.GET)
        return JsonResponse(TransactionAnalyticsService.serialize_report_json(report))


# ==============================================================================
# TABLERO INTERACTIVO DE GANANCIAS Y EVOLUCIÓN DE TASAS (SCRUM-152)
# ==============================================================================

class ProfitDashboardView(RoleRequiredMixin, TemplateView):
    """
    Tablero gerencial interactivo con gráficos Chart.js responsivos de tendencias
    de volumen operado, márgenes de spread, comisiones, utilidades netas y evolución
    histórica de cotizaciones (SCRUM-152).
    """
    allowed_roles = ('admin', 'operator')
    template_name = 'transactions/dashboard_profits.html'

    def get_context_data(self, **kwargs) -> Dict[str, Any]:
        context = super().get_context_data(**kwargs)
        report = TransactionAnalyticsService.get_analytics_report(self.request.GET)
        context.update(report)
        context['initial_chart_data'] = TransactionAnalyticsService.serialize_report_json(report)
        context['query_string'] = self.request.GET.urlencode()
        return context
