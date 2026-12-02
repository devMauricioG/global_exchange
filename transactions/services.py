"""
Módulo de servicios transaccionales para operaciones cambiarias (transactions).

Provee la lógica de negocio atómica (:class:`TransactionService`) para formalizar
órdenes de compra y venta de divisas en estado PENDIENTE, validando la vigencia
de cotizaciones congeladas en sesión o cotizaciones en vivo, comprobando límites
operativos y asociando los instrumentos de pago y acreditación del cliente.
"""

from datetime import timedelta
from decimal import Decimal
import logging
from typing import Any, Dict, Optional, Tuple, Union

from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import HttpRequest
from django.utils import timezone

from customers.models import Cliente
from payments.models import PaymentMethod, ReceivingMethod
from rates.models import Currency, ExchangeRate
from rates.services import (
    OperationLimitValidationService,
    QuoteFreezeService,
    RateCalculationService,
    get_active_customer,
)
from .models import Transaction

logger = logging.getLogger(__name__)


class TransactionService:
    """
    Servicio transaccional atómico para el registro y formalización de órdenes de cambio.

    Garantiza la consistencia financiera, el respeto de límites operativos por segmento
    y la validez de los tokens de congelamiento de cotizaciones durante el flujo de orden.
    """

    @classmethod

    def _resolve_customer(
        cls,
        request: Optional[HttpRequest] = None,
        cliente: Optional[Cliente] = None,
    ) -> Cliente:
        """
        Resuelve y valida la presencia de una instancia activa de Cliente.
        """
        target_client = cliente
        if not target_client and request:
            target_client = get_active_customer(request)

        if not target_client or not isinstance(target_client, Cliente):
            raise ValidationError({
                'cliente': 'No se pudo identificar un cliente activo para procesar la transacción.'
            })
        return target_client

    @classmethod
    def _validate_payment_and_receiving_methods(
        cls,
        cliente: Cliente,
        medio_pago_id: Union[int, str, PaymentMethod],
        medio_acreditacion_id: Union[int, str, ReceivingMethod],
    ) -> tuple[PaymentMethod, ReceivingMethod]:
        """
        Valida que los medios de pago y acreditación indicados existan, estén activos
        y pertenezcan al cliente titular de la orden.
        """
        if isinstance(medio_pago_id, PaymentMethod):
            medio_pago = medio_pago_id
        else:
            try:
                medio_pago = PaymentMethod.objects.get(
                    id=int(medio_pago_id),
                    cliente=cliente,
                    activo=True,
                )
            except (PaymentMethod.DoesNotExist, ValueError, TypeError):
                raise ValidationError({
                    'medio_pago_origen': 'El medio de pago seleccionado es inválido, inactivo o no pertenece al cliente.'
                })

        if isinstance(medio_acreditacion_id, ReceivingMethod):
            medio_acreditacion = medio_acreditacion_id
        else:
            try:
                medio_acreditacion = ReceivingMethod.objects.get(
                    id=int(medio_acreditacion_id),
                    cliente=cliente,
                    activo=True,
                )
            except (ReceivingMethod.DoesNotExist, ValueError, TypeError):
                raise ValidationError({
                    'medio_acreditacion_destino': 'El medio de acreditación seleccionado es inválido, inactivo o no pertenece al cliente.'
                })

        return medio_pago, medio_acreditacion

    @classmethod
    def create_order_from_frozen_quote(
        cls,
        request: HttpRequest,
        token: str,
        medio_pago_id: Union[int, str, PaymentMethod],
        medio_acreditacion_id: Union[int, str, ReceivingMethod],
        cliente: Optional[Cliente] = None,
        usuario: Any = None,
        observaciones: str = '',
    ) -> Transaction:
        """
        Crea y formaliza una transacción en estado PENDIENTE utilizando los datos de una
        cotización congelada previamente en sesión.

        :param request: Solicitud HTTP con la sesión activa.
        :type request: django.http.HttpRequest
        :param token: Token de congelamiento (ej. QTZ-XXXXXXXX).
        :type token: str
        :param medio_pago_id: ID o instancia del medio de pago de origen.
        :param medio_acreditacion_id: ID o instancia de la cuenta de acreditación destino.
        :param cliente: Cliente opcional si se desea forzar una instancia específica.
        :param usuario: Usuario operador/cajero autenticado que formaliza.
        :param observaciones: Notas adicionales para la orden.
        :return: Instancia de Transaction creada en estado PENDIENTE.
        :rtype: transactions.models.Transaction
        :raises django.core.exceptions.ValidationError: Si el token o los parámetros son inválidos.
        """
        # 1. Validar cotización congelada en sesión
        is_valid, frozen_data, msg = QuoteFreezeService.validate_quote_token(request, token)
        if not is_valid or not frozen_data:
            raise ValidationError({'token': msg})

        calc = frozen_data.get('calculation', {})
        if not calc:
            raise ValidationError({'token': 'Los datos de cotización congelada se encuentran corruptos o incompletos.'})

        # 2. Resolver y validar cliente
        resolved_client = cls._resolve_customer(request=request, cliente=cliente)

        # 3. Validar instrumentos de pago y acreditación
        medio_pago, medio_acreditacion = cls._validate_payment_and_receiving_methods(
            cliente=resolved_client,
            medio_pago_id=medio_pago_id,
            medio_acreditacion_id=medio_acreditacion_id,
        )

        # 4. Obtener modelos de Moneda
        base_code = calc['base_currency']['code']
        target_code = calc['target_currency']['code']

        base_curr = Currency.objects.filter(code=base_code, is_active=True).first()
        target_curr = Currency.objects.filter(code=target_code, is_active=True).first()

        if not base_curr or not target_curr:
            raise ValidationError({'currency': 'Una de las divisas involucradas ya no se encuentra activa en el sistema.'})

        # 5. Re-validar límites operativos para el cliente y monto base
        base_amount = Decimal(str(calc['base_amount']))
        OperationLimitValidationService.validate_operation_amount(
            segment_or_customer=resolved_client,
            currency=base_curr,
            amount=base_amount,
            cliente=resolved_client,
            raise_exception=True,
        )

        # 6. Mapear montos de origen y destino según tipo de operación
        op_type_str = str(calc['operation_type']).upper().strip()
        tipo_op = Transaction.TipoOperacion.COMPRA if op_type_str == 'BUY' else Transaction.TipoOperacion.VENTA

        official_rate = Decimal(str(calc['official_rate']))
        total_commission = Decimal(str(calc['total_commission']))
        net_rate = Decimal(str(calc['final_effective_rate']))
        net_target_amount = Decimal(str(calc['net_target_amount']))

        if tipo_op == Transaction.TipoOperacion.VENTA:
            # VENTA: Cliente entrega base currency (monto_origen), recibe target currency (monto_destino)
            monto_origen = base_amount
            monto_destino = net_target_amount
        else:
            # COMPRA: Cliente entrega target currency (monto_origen), recibe base currency (monto_destino)
            monto_origen = net_target_amount
            monto_destino = base_amount

        exchange_rate_obj = None
        ex_id = calc.get('exchange_rate_id')
        if ex_id:
            exchange_rate_obj = ExchangeRate.objects.filter(id=ex_id).first()

        operator_user = usuario
        if not operator_user and request and hasattr(request, 'user') and request.user.is_authenticated:
            operator_user = request.user

        # 7. Operación atómica en BD y descongelamiento de sesión
        with transaction.atomic():
            tx = Transaction(
                cliente=resolved_client,
                tipo_operacion=tipo_op,
                base_currency=base_curr,
                target_currency=target_curr,
                exchange_rate=exchange_rate_obj,
                tasa_base=official_rate,
                comision_segmento=total_commission,
                tasa_neta=net_rate,
                monto_origen=monto_origen,
                monto_destino=monto_destino,
                medio_pago_origen=medio_pago,
                medio_acreditacion_destino=medio_acreditacion,
                estado=Transaction.Estado.PENDIENTE,
                token_congelamiento=token,
                usuario=operator_user,
                observaciones=observaciones.strip(),
            )
            tx.save()

            # Eliminar la cotización congelada de la sesión para evitar reutilización del token
            QuoteFreezeService.unfreeze_quote(request, token=token)

            logger.info(
                f"Transacción congelada creada exitosamente: {tx.codigo_referencia} "
                f"para cliente {resolved_client.id} (Token: {token})"
            )
            return tx

    @classmethod
    def create_order_from_live_quote(
        cls,
        request: Optional[HttpRequest],
        base_currency_code: str,
        target_currency_code: str,
        amount: Union[Decimal, float, int, str],
        operation_type: str,
        is_source_base: bool,
        medio_pago_id: Union[int, str, PaymentMethod],
        medio_acreditacion_id: Union[int, str, ReceivingMethod],
        cliente: Optional[Cliente] = None,
        usuario: Any = None,
        observaciones: str = '',
    ) -> Transaction:
        """
        Crea y formaliza una transacción en estado PENDIENTE utilizando una cotización calculada en vivo.

        :param request: Solicitud HTTP opcional.
        :param base_currency_code: Código de moneda base (ej. 'USD').
        :param target_currency_code: Código de moneda objetivo (ej. 'PYG').
        :param amount: Monto ingresado por el usuario.
        :param operation_type: 'BUY' o 'SELL' (o 'COMPRA' / 'VENTA').
        :param is_source_base: True si el monto ingresado está en divisa base.
        :param medio_pago_id: ID del medio de pago de origen.
        :param medio_acreditacion_id: ID de la cuenta de acreditación destino.
        :param cliente: Instancia explícita de Cliente (opcional).
        :param usuario: Usuario operador/cajero.
        :param observaciones: Comentarios adicionales.
        :return: Instancia de Transaction creada en estado PENDIENTE.
        :rtype: transactions.models.Transaction
        """
        resolved_client = cls._resolve_customer(request=request, cliente=cliente)

        medio_pago, medio_acreditacion = cls._validate_payment_and_receiving_methods(
            cliente=resolved_client,
            medio_pago_id=medio_pago_id,
            medio_acreditacion_id=medio_acreditacion_id,
        )

        op_type_norm = str(operation_type).upper().strip()
        if op_type_norm in ('COMPRA', 'BUY'):
            op_calc = 'BUY'
            tipo_op = Transaction.TipoOperacion.COMPRA
        elif op_type_norm in ('VENTA', 'SELL'):
            op_calc = 'SELL'
            tipo_op = Transaction.TipoOperacion.VENTA
        else:
            raise ValidationError({'operation_type': "Tipo de operación no válido (debe ser COMPRA o VENTA)."})

        # Calcular cotización en vivo con validación de límites
        calc = RateCalculationService.calculate_quotation_by_codes(
            base_currency_code=base_currency_code,
            target_currency_code=target_currency_code,
            segment_or_customer=resolved_client,
            amount=amount,
            operation_type=op_calc,
            is_source_base=is_source_base,
        )

        base_curr = Currency.objects.filter(code=base_currency_code.upper().strip(), is_active=True).first()
        target_curr = Currency.objects.filter(code=target_currency_code.upper().strip(), is_active=True).first()

        if not base_curr or not target_curr:
            raise ValidationError({'currency': 'Moneda base o destino no encontrada o inactiva.'})

        base_amount = Decimal(str(calc['base_amount']))
        OperationLimitValidationService.validate_operation_amount(
            segment_or_customer=resolved_client,
            currency=base_curr,
            amount=base_amount,
            cliente=resolved_client,
            raise_exception=True,
        )

        official_rate = Decimal(str(calc['official_rate']))
        total_commission = Decimal(str(calc['total_commission']))
        net_rate = Decimal(str(calc['final_effective_rate']))
        net_target_amount = Decimal(str(calc['net_target_amount']))

        if tipo_op == Transaction.TipoOperacion.VENTA:
            monto_origen = base_amount
            monto_destino = net_target_amount
        else:
            monto_origen = net_target_amount
            monto_destino = base_amount

        exchange_rate_obj = None
        ex_id = calc.get('exchange_rate_id')
        if ex_id:
            exchange_rate_obj = ExchangeRate.objects.filter(id=ex_id).first()

        operator_user = usuario
        if not operator_user and request and hasattr(request, 'user') and request.user.is_authenticated:
            operator_user = request.user

        with transaction.atomic():
            tx = Transaction(
                cliente=resolved_client,
                tipo_operacion=tipo_op,
                base_currency=base_curr,
                target_currency=target_curr,
                exchange_rate=exchange_rate_obj,
                tasa_base=official_rate,
                comision_segmento=total_commission,
                tasa_neta=net_rate,
                monto_origen=monto_origen,
                monto_destino=monto_destino,
                medio_pago_origen=medio_pago,
                medio_acreditacion_destino=medio_acreditacion,
                estado=Transaction.Estado.PENDIENTE,
                usuario=operator_user,
                observaciones=observaciones.strip(),
            )
            tx.save()

            logger.info(
                f"Transacción en vivo creada exitosamente: {tx.codigo_referencia} "
                f"para cliente {resolved_client.id}"
            )
            return tx

    EXPIRATION_DURATION_SECONDS = 300  # 5 minutos

    @classmethod
    def is_transaction_expired(cls, tx: Transaction) -> bool:
        """
        Determina si una transacción en estado PENDIENTE ha expirado.

        Una transacción expira si se encuentra en estado PENDIENTE y han transcurrido
        más de 5 minutos (300 segundos) desde su fecha de creación (created_at).

        :param tx: Instancia de Transaction a evaluar.
        :type tx: transactions.models.Transaction
        :return: True si ha expirado, False en caso contrario.
        :rtype: bool
        """
        if not tx or tx.estado != Transaction.Estado.PENDIENTE:
            return False

        now = timezone.now()
        elapsed_seconds = (now - tx.created_at).total_seconds()
        return elapsed_seconds >= cls.EXPIRATION_DURATION_SECONDS

    @classmethod
    def check_and_cancel_single(cls, tx: Transaction) -> bool:
        """
        Evalúa si una transacción individual ha expirado y la transiciona a CANCELADA en BD.

        :param tx: Instancia de Transaction.
        :type tx: transactions.models.Transaction
        :return: True si la orden fue cancelada por expiración, False si sigue vigente o completada.
        :rtype: bool
        """
        if cls.is_transaction_expired(tx):
            motivo_expiracion = (
                f"[Expiración Automática] Cotización congelada vencida "
                f"(límite de {cls.EXPIRATION_DURATION_SECONDS // 60} minutos excedido sin confirmación de pago)."
            )
            tx.mark_as_cancelled(motivo=motivo_expiracion)
            logger.info(f"Transacción {tx.codigo_referencia} cancelada automáticamente por expiración.")
            return True
        return False

    @classmethod
    def cancel_expired_transactions(cls) -> int:
        """
        Consulta y cancela de manera atómica en lote todas las transacciones PENDIENTES
        cuya fecha de creación haya superado el tiempo límite de 5 minutos.

        :return: Cantidad total de transacciones canceladas en el proceso.
        :rtype: int
        """
        now = timezone.now()
        cutoff_time = now - timedelta(seconds=cls.EXPIRATION_DURATION_SECONDS)

        pending_expired_qs = Transaction.objects.filter(
            estado=Transaction.Estado.PENDIENTE,
            created_at__lte=cutoff_time,
        )

        count = 0
        with transaction.atomic():
            for tx in pending_expired_qs:
                if cls.check_and_cancel_single(tx):
                    count += 1

        if count > 0:
            logger.info(f"Se cancelaron automáticamente {count} transacciones expiradas por tiempo de cotización.")
        return count

    @classmethod
    def cancel_transaction_by_customer(
        cls,
        transaction_id: Union[int, str],
        cliente: Cliente,
        usuario: Any = None,
        motivo: str = '',
    ) -> Transaction:
        """
        Ejecuta la anulación manual de una transacción pendiente por solicitud del cliente.

        :param transaction_id: Identificador de la transacción.
        :param cliente: Cliente titular autenticado (para verificación de permisos IDOR).
        :param usuario: Usuario operador/cliente que solicita la anulación.
        :param motivo: Motivo explicativo opcional ingresado por el usuario.
        :return: Instancia de Transaction actualizada en estado CANCELADA.
        :rtype: transactions.models.Transaction
        :raises django.core.exceptions.ValidationError: Si la orden no existe, no pertenece al cliente o no está PENDIENTE.
        """
        try:
            tx = Transaction.objects.select_related('cliente').get(id=int(transaction_id))
        except (Transaction.DoesNotExist, ValueError, TypeError):
            raise ValidationError({'transaction': 'La transacción solicitada no fue encontrada.'})

        # Control de seguridad IDOR: verificar pertenencia del cliente
        if tx.cliente_id != cliente.id:
            raise ValidationError({
                'cliente': 'No tenés permisos para cancelar esta transacción ya que no pertenece a tu ficha de cliente.'
            })

        # Verificar si ya había expirado automáticamente
        if cls.check_and_cancel_single(tx):
            raise ValidationError({
                'estado': 'La cotización de esta orden ha expirado (límite de 5 min) y la transacción fue cancelada automáticamente.'
            })

        if tx.estado != Transaction.Estado.PENDIENTE:
            raise ValidationError({
                'estado': f'La transacción se encuentra en estado "{tx.get_estado_display()}" y no puede ser anulada.'
            })

        motivo_final = motivo.strip() or "Anulación manual realizada por el cliente titular."
        if usuario and hasattr(usuario, 'username'):
            motivo_final = f"{motivo_final} (Solicitado por: {usuario.username})"

        with transaction.atomic():
            tx.mark_as_cancelled(motivo=motivo_final)
            logger.info(f"Transacción {tx.codigo_referencia} anulada manualmente por cliente {cliente.id}.")
            return tx

    # ==========================================================================
    # ORQUESTACIÓN DE PAGO Y LIQUIDACIÓN (SCRUM-94 / SCRUM-87)
    # ==========================================================================

    @classmethod
    def process_payment_confirmation(
        cls,
        transaction_obj: Union[int, str, Transaction],
        gateway: str,
        referencia_externa: str,
        monto_pagado: Union[Decimal, float, int, str],
        moneda_pagada: str,
        datos_adicionales: Optional[Dict[str, Any]] = None,
        usuario_operador: Optional[Any] = None,
        fecha_pago: Optional[Any] = None,
    ) -> Transaction:
        """
        Orquesta y procesa la confirmación atómica de pago y liquidación de una orden cambiaria (SCRUM-94 / SCRUM-87).

        Ejecuta las validaciones de consistencia financiera e integridad:

        - Resuelve la orden cambiaria asegurando su existencia.
        - **Idempotencia estricta**: si la orden ya se encuentra COMPLETADA con la misma referencia de pago,
          retorna la transacción sin duplicar asientos contables ni alterar estados.
        - Valida que la transacción no haya sido cancelada previamente ni se encuentre en un estado terminal inválido.
        - Comprueba que el monto pagado coincida de manera exacta con el `monto_origen` de la orden.
        - Comprueba que la divisa informada coincida exactamente con la `moneda_origen` de la orden.
        - Transiciona atómicamente la orden cambiaria de PENDIENTE a COMPLETADA registrando `fecha_pago`,
          `referencia_externa_pago`, `pasarela_pago`, notas de auditoría, y actualiza los registros
          asociados de pasarela (:class:`payments.models.PaymentGatewayRecord`) a COMPLETADO.

        :param transaction_obj: ID numérico o instancia de :class:`~transactions.models.Transaction`.
        :type transaction_obj: int or str or transactions.models.Transaction
        :param gateway: Pasarela o medio tecnológico utilizado (ej. 'STRIPE', 'SIPAP', 'EFECTIVO').
        :type gateway: str
        :param referencia_externa: Identificador devuelto por la pasarela o comprobante interbancario.
        :type referencia_externa: str
        :param monto_pagado: Monto exacto cobrado o transferido.
        :type monto_pagado: decimal.Decimal or float or int or str
        :param moneda_pagada: Código ISO de la divisa del pago (ej. 'USD', 'PYG').
        :type moneda_pagada: str
        :param datos_adicionales: Metadatos adicionales de la liquidación (opcional).
        :type datos_adicionales: dict or None
        :param usuario_operador: Usuario operador o cajero que formalizó la liquidación (opcional).
        :type usuario_operador: Any or None
        :param fecha_pago: Marca temporal informada del pago (opcional).
        :type fecha_pago: datetime.datetime or None
        :return: Instancia de Transaction liquidada en estado COMPLETADA.
        :rtype: transactions.models.Transaction
        :raises django.core.exceptions.ValidationError: Ante discrepancias en montos, monedas o estados incompatibles.
        """
        if isinstance(transaction_obj, Transaction):
            tx = transaction_obj
        else:
            try:
                tx = Transaction.objects.select_related('cliente', 'base_currency', 'target_currency').get(id=int(transaction_obj))
            except (Transaction.DoesNotExist, ValueError, TypeError):
                raise ValidationError({'transaction': f'No se encontró la transacción cambiaria especificada: {transaction_obj}.'})

        ref = (referencia_externa or '').strip()
        if not ref:
            raise ValidationError({'referencia_externa': 'Debe suministrarse una referencia externa válida para liquidar el pago.'})

        gateway_str = (gateway or 'PASARELA').strip().upper()

        # 1. Idempotencia estricta
        if tx.estado == Transaction.Estado.COMPLETADA:
            if tx.referencia_externa_pago == ref or not tx.referencia_externa_pago:
                logger.info('Transacción %s ya fue completada previamente con referencia %s. Omitiendo duplicado.', tx.codigo_referencia, ref)
                return tx
            raise ValidationError({
                'estado': f'La transacción {tx.codigo_referencia} ya fue completada con una referencia de pago diferente ({tx.referencia_externa_pago}).'
            })

        # 2. Control de estado previo
        if tx.estado == Transaction.Estado.CANCELADA:
            raise ValidationError({
                'estado': f'No es posible confirmar el pago de la transacción {tx.codigo_referencia} porque se encuentra CANCELADA.'
            })

        if tx.estado != Transaction.Estado.PENDIENTE:
            raise ValidationError({
                'estado': f'La transacción {tx.codigo_referencia} se encuentra en estado "{tx.get_estado_display()}" y no admite confirmación de pago.'
            })

        # 3. Validación de integridad del monto
        try:
            amount_decimal = Decimal(str(monto_pagado))
        except Exception:
            raise ValidationError({'monto': 'El monto informado para la confirmación de pago no es un número válido.'})

        if amount_decimal <= Decimal('0.00'):
            raise ValidationError({'monto': 'El monto de pago debe ser mayor a cero.'})

        expected_amount = tx.monto_origen
        if amount_decimal != expected_amount:
            raise ValidationError({
                'monto': f'Discrepancia en el monto de pago: la transacción requiere {expected_amount} pero se informó un pago de {amount_decimal}.'
            })

        # 4. Validación de divisa
        currency_code = (moneda_pagada or '').strip().upper()
        expected_currency = getattr(tx.moneda_origen, 'code', 'PYG').upper() if hasattr(tx, 'moneda_origen') else 'PYG'
        if currency_code != expected_currency:
            raise ValidationError({
                'moneda': f'Discrepancia en la divisa: la transacción espera cobrar en {expected_currency} pero el pago se recibió en {currency_code}.'
            })

        # 5. Transición atómica a COMPLETADA
        payment_time = fecha_pago or timezone.now()
        display_gateway = 'Stripe' if gateway_str == 'STRIPE' else ('SIPAP' if gateway_str == 'SIPAP' else gateway_str)
        note = f'Pago liquidado exitosamente vía {display_gateway} [Ref: {ref}].'
        if datos_adicionales:
            detalles = ', '.join(f'{k}={v}' for k, v in datos_adicionales.items() if v)
            if detalles:
                note = f'{note} ({detalles})'

        with transaction.atomic():
            if tx.observaciones:
                tx.observaciones = f'{tx.observaciones}\n{note}'
            else:
                tx.observaciones = note

            tx.mark_as_completed(
                user=usuario_operador,
                fecha_pago=payment_time,
                referencia_externa=ref,
                pasarela=gateway_str,
                save=True,
            )

            # Sincronizar PaymentGatewayRecord si existe
            try:
                from payments.models import PaymentGatewayRecord
                PaymentGatewayRecord.objects.filter(
                    gateway=gateway_str,
                    referencia_externa=ref,
                ).update(
                    transaction=tx,
                    cliente=tx.cliente,
                    estado=PaymentGatewayRecord.Estado.COMPLETADO,
                )
            except Exception as exc:
                logger.warning('No se pudo actualizar PaymentGatewayRecord para ref %s: %s', ref, str(exc))

            logger.info('Transacción %s liquidada y completada exitosamente vía %s [%s].', tx.codigo_referencia, gateway_str, ref)
            return tx

    @classmethod
    def confirm_stripe_payment(
        cls,
        transaction_obj: Union[int, str, Transaction],
        payment_reference: str,
        monto: Union[Decimal, float, int, str],
        moneda: str = 'USD',
        metadata: Optional[Dict[str, Any]] = None,
        usuario_operador: Optional[Any] = None,
        fecha_pago: Optional[Any] = None,
    ) -> Transaction:
        """
        Método de conveniencia para orquestar la confirmación de cobros recibidos vía Stripe.
        """
        return cls.process_payment_confirmation(
            transaction_obj=transaction_obj,
            gateway='STRIPE',
            referencia_externa=payment_reference,
            monto_pagado=monto,
            moneda_pagada=moneda,
            datos_adicionales=metadata,
            usuario_operador=usuario_operador,
            fecha_pago=fecha_pago,
        )

    @classmethod
    def confirm_sipap_payment(
        cls,
        transaction_obj: Union[int, str, Transaction],
        codigo_transferencia: str,
        monto: Union[Decimal, float, int, str],
        moneda: str = 'PYG',
        banco_origen: Optional[str] = None,
        cuenta_origen: Optional[str] = None,
        titular_origen: Optional[str] = None,
        usuario_operador: Optional[Any] = None,
        fecha_pago: Optional[Any] = None,
    ) -> Transaction:
        """
        Método de conveniencia para orquestar la confirmación de transferencias locales SIPAP.
        """
        datos = {}
        if banco_origen:
            datos['banco_origen'] = banco_origen
        if cuenta_origen:
            datos['cuenta_origen'] = cuenta_origen
        if titular_origen:
            datos['titular_origen'] = titular_origen

        return cls.process_payment_confirmation(
            transaction_obj=transaction_obj,
            gateway='SIPAP',
            referencia_externa=codigo_transferencia,
            monto_pagado=monto,
            moneda_pagada=moneda,
            datos_adicionales=datos,
            usuario_operador=usuario_operador,
            fecha_pago=fecha_pago,
        )

    @classmethod
    def reject_payment_and_cancel(
        cls,
        transaction_obj: Union[int, str, Transaction],
        gateway: str,
        referencia_externa: str,
        motivo: str = 'Pago rechazado por la pasarela de pagos.',
        usuario_operador: Optional[Any] = None,
    ) -> Transaction:
        """
        Transiciona atómicamente la orden cambiaria a CANCELADA ante un rechazo de pago en pasarela (SCRUM-87 / SCRUM-94).
        """
        if isinstance(transaction_obj, Transaction):
            tx = transaction_obj
        else:
            try:
                tx = Transaction.objects.get(id=int(transaction_obj))
            except (Transaction.DoesNotExist, ValueError, TypeError):
                raise ValidationError({'transaction': 'La transacción solicitada no existe.'})

        if tx.estado == Transaction.Estado.COMPLETADA:
            raise ValidationError({'estado': 'No es posible cancelar una transacción que ya fue COMPLETADA.'})

        gateway_str = (gateway or 'PASARELA').strip().upper()
        ref = (referencia_externa or '').strip()

        if tx.estado == Transaction.Estado.PENDIENTE:
            with transaction.atomic():
                motivo_cancel = f"[Rechazo de Pago - {gateway_str}] Transacción cancelada: transferencia {gateway_str} rechazada [{motivo}]. Ref: {ref}"
                tx.mark_as_cancelled(motivo=motivo_cancel)
                if usuario_operador:
                    tx.usuario = usuario_operador
                    tx.save(update_fields=['usuario', 'updated_at'])

                try:
                    from payments.models import PaymentGatewayRecord
                    PaymentGatewayRecord.objects.filter(
                        gateway=gateway_str,
                        referencia_externa=ref,
                    ).update(
                        estado=PaymentGatewayRecord.Estado.FALLIDO,
                        error_mensaje=motivo,
                    )
                except Exception as exc:
                    logger.warning('No se pudo actualizar PaymentGatewayRecord a FALLIDO: %s', str(exc))

                logger.info('Transacción %s cancelada debido a rechazo de pago en %s [%s].', tx.codigo_referencia, gateway_str, ref)

        return tx

    @classmethod
    def _resolve_currency_obj(cls, currency: Union[Currency, str]) -> Currency:
        """Resuelve una instancia activa de Currency a partir de objeto o código ISO."""
        if isinstance(currency, Currency):
            return currency
        code = str(currency or '').strip().upper()
        curr = Currency.objects.filter(code=code, is_active=True).first() or Currency.objects.filter(code=code).first()
        if not curr:
            raise ValidationError({'currency': f'No se encontró la divisa "{currency}".'})
        return curr

    @classmethod
    def _normalize_denomination_dict(
        cls,
        raw_denoms: Optional[Union[Dict[Any, Any], list]],
        currency: Currency,
    ) -> Tuple[Dict[str, int], Dict[int, int]]:
        """
        Normaliza un diccionario o lista de billetes a:
        - ``by_value``: ``{valor_str: cantidad}`` (ej. ``{'100': 2}``)
        - ``by_denom_id``: ``{CurrencyDenomination.id: cantidad}`` si existen denominaciones cargadas.
        """
        if not raw_denoms:
            return {}, {}

        from apps.cash.inventory_models import CurrencyDenomination

        parsed_counts: Dict[Decimal, int] = {}
        if isinstance(raw_denoms, list):
            for item in raw_denoms:
                val = Decimal(str(item))
                parsed_counts[val] = parsed_counts.get(val, 0) + 1
        elif isinstance(raw_denoms, dict):
            for key, qty in raw_denoms.items():
                count = int(qty)
                if count <= 0:
                    continue
                val = Decimal(str(key))
                parsed_counts[val] = parsed_counts.get(val, 0) + count

        by_value: Dict[str, int] = {}
        by_denom_id: Dict[int, int] = {}
        denoms_by_val = {
            d.value: d
            for d in CurrencyDenomination.objects.filter(currency=currency, is_active=True)
        }

        for val, count in parsed_counts.items():
            key_str = str(int(val)) if val == int(val) else f"{val:.2f}"
            by_value[key_str] = by_value.get(key_str, 0) + count
            denom_obj = denoms_by_val.get(val.quantize(Decimal('0.01')))
            if denom_obj:
                by_denom_id[denom_obj.id] = by_denom_id.get(denom_obj.id, 0) + count

        return by_value, by_denom_id

    @classmethod
    def _compute_denomination_breakdown(
        cls,
        stock_by_value: Dict[Decimal, int],
        target_amount: Decimal,
    ) -> Optional[Dict[Decimal, int]]:
        """
        Calcula una combinación válida de billetes/monedas disponibles en caja para cubrir
        exactamente ``target_amount`` respetando las cantidades máximas por denominación.

        Trabaja en unidades enteras escaladas por 100 (centavos) para evitar errores de punto flotante.
        """
        target_cents = int((target_amount * Decimal('100')).to_integral_value())
        if target_cents == 0:
            return {}
        if target_cents < 0:
            return None

        items = sorted(
            [
                (val, int((val * Decimal('100')).to_integral_value()), int(qty))
                for val, qty in stock_by_value.items()
                if qty > 0 and val > Decimal('0')
            ],
            key=lambda x: x[1],
            reverse=True,
        )
        if not items:
            return None

        # 1. Intento voraz (Greedy) de mayor a menor denominación
        rem = target_cents
        greedy_plan: Dict[Decimal, int] = {}
        for val, val_cents, avail in items:
            if val_cents <= 0 or val_cents > rem:
                continue
            take = min(rem // val_cents, avail)
            if take > 0:
                greedy_plan[val] = take
                rem -= take * val_cents
            if rem == 0:
                return greedy_plan

        # 2. Backtracking acotado con poda por suma máxima restante
        suffix_max = [0] * (len(items) + 1)
        for i in range(len(items) - 1, -1, -1):
            suffix_max[i] = suffix_max[i + 1] + items[i][1] * items[i][2]

        if suffix_max[0] < target_cents:
            return None

        memo_failed = set()

        def backtrack(idx: int, rem_cents: int, current: Dict[Decimal, int]) -> Optional[Dict[Decimal, int]]:
            if rem_cents == 0:
                return current
            if idx >= len(items) or rem_cents < 0 or rem_cents > suffix_max[idx]:
                return None
            state = (idx, rem_cents)
            if state in memo_failed:
                return None

            val, val_cents, avail = items[idx]
            max_take = min(rem_cents // val_cents, avail) if val_cents > 0 else 0
            for take in range(max_take, -1, -1):
                next_plan = current.copy()
                if take > 0:
                    next_plan[val] = take
                res = backtrack(idx + 1, rem_cents - take * val_cents, next_plan)
                if res is not None:
                    return res

            memo_failed.add(state)
            return None

        return backtrack(0, target_cents, {})

    @classmethod
    def resolve_active_cash_shift(
        cls,
        shift: Optional[Union[Any, int, str]] = None,
        cashier: Optional[Any] = None,
        prefer_kiosk: bool = False,
    ) -> Any:
        """
        Resuelve y valida que exista un turno de caja (``CashShift`` / ``TurnoCaja``)
        en estado ``OPEN`` para procesar operaciones presenciales o de kiosco (SCRUM-137).

        :param shift: Instancia de ``CashShift``, ``CashRegister``, ID numérico, número de turno o código de caja.
        :param cashier: Usuario cajero/operador opcional para inferir su turno activo.
        :param prefer_kiosk: Si ``True`` y ``shift`` es ``None``, prioriza turnos abiertos de cajas tipo Kiosco/Tótem.
        :return: Instancia abierta de :class:`~apps.cash.models.CashShift`.
        :raises apps.cash.services.CashShiftError: Si no se encuentra un turno abierto válido.
        """
        from django.db.models import Q
        from apps.cash.models import CashRegister, CashShift, ShiftStatus
        from apps.cash.services import CashShiftError

        target_shift: Optional[CashShift] = None

        if isinstance(shift, CashShift):
            target_shift = shift
        elif isinstance(shift, CashRegister):
            target_shift = shift.current_shift
            if not target_shift:
                raise CashShiftError(f"La caja {shift.register_code} no cuenta con un turno abierto.")
        elif shift is not None:
            if isinstance(shift, int) or (isinstance(shift, str) and shift.isdigit()):
                target_shift = (
                    CashShift.objects.filter(id=int(shift))
                    .select_related('cash_register', 'cashier')
                    .first()
                )
            if not target_shift and isinstance(shift, str):
                shift_key = shift.strip()
                target_shift = (
                    CashShift.objects.filter(shift_number=shift_key)
                    .select_related('cash_register', 'cashier')
                    .first()
                )
                if not target_shift:
                    reg = CashRegister.objects.filter(register_code__iexact=shift_key).first()
                    if reg:
                        target_shift = reg.current_shift
                        if not target_shift:
                            raise CashShiftError(f"La caja {reg.register_code} no cuenta con un turno abierto.")
            if not target_shift:
                raise CashShiftError(f"No se encontró el turno de caja con identificador '{shift}'.")
        else:
            open_qs = CashShift.objects.filter(status=ShiftStatus.OPEN).select_related('cash_register', 'cashier')
            if cashier and getattr(cashier, 'is_authenticated', False):
                target_shift = open_qs.filter(cashier=cashier).first()

            if not target_shift and prefer_kiosk:
                target_shift = open_qs.filter(
                    Q(cash_register__register_code__icontains='KIOSK')
                    | Q(cash_register__register_code__icontains='TOTEM')
                    | Q(cash_register__name__icontains='KIOSK')
                    | Q(cash_register__name__icontains='KIOSCO')
                ).first()

            if not target_shift:
                target_shift = open_qs.first()

            if not target_shift:
                raise CashShiftError("No existe un turno de caja abierto para registrar el cobro/pago en efectivo.")

        if not target_shift.is_open:
            raise CashShiftError(f"El turno de caja {target_shift.shift_number} no se encuentra abierto para operar.")

        return target_shift

    @classmethod
    def check_cash_shift_availability(
        cls,
        *,
        shift: Optional[Union[Any, int, str]] = None,
        currency_out: Union[Currency, str],
        amount_out: Union[Decimal, float, int, str],
        currency_in: Optional[Union[Currency, str]] = None,
        amount_in: Optional[Union[Decimal, float, int, str]] = None,
        denominations_in: Optional[Union[Dict[Any, Any], list]] = None,
        denominations_out: Optional[Union[Dict[Any, Any], list]] = None,
        cashier: Optional[Any] = None,
        prefer_kiosk: bool = False,
    ) -> Dict[str, Any]:
        """
        Consulta de pre-validación sobre la disponibilidad de **saldo** y **denominaciones**
        en el ``TurnoCaja`` (``CashShift``) antes de procesar el pago o entrega en efectivo (SCRUM-137).

        Verifica en orden:

        1. Que el turno de caja esté abierto (``OPEN``).
        2. Que el saldo acumulado en ``TurnoCaja`` para ``currency_out`` cubra ``amount_out``.
        3. Si el inventario físico de billetes (``BanknoteInventory`` de la caja o
           ``denominations_breakdown_json`` del turno) está activo para ``currency_out``,
           que existan piezas suficientes para entregar ``amount_out`` (o las ``denominations_out`` pedidas).

        :return: Diccionario con estado de disponibilidad, turno resuelto y desglose calculado.
        :raises apps.cash.services.CashShiftError: Si no hay turno abierto válido.
        :raises apps.cash.services.InsufficientCashBalanceError: Si falta saldo o denominaciones para dispensar.
        """
        from apps.cash.inventory_models import BanknoteInventory, CurrencyDenomination, LocationType
        from apps.cash.services import InsufficientCashBalanceError

        target_shift = cls.resolve_active_cash_shift(
            shift=shift,
            cashier=cashier,
            prefer_kiosk=prefer_kiosk,
        )
        curr_out = cls._resolve_currency_obj(currency_out)
        amt_out = Decimal(str(amount_out))
        if amt_out <= Decimal('0'):
            raise ValidationError({'monto_destino': 'El monto a dispensar en efectivo debe ser mayor a cero.'})

        # 1. Validación de saldo monetario total del TurnoCaja
        available_balance = target_shift.calculate_current_balance(curr_out.code)
        if available_balance < amt_out:
            raise InsufficientCashBalanceError(
                f"Saldo insuficiente en turno {target_shift.shift_number} ({target_shift.cash_register.register_code}) "
                f"para {curr_out.code}. Disponible: {available_balance:,.2f}, Requerido: {amt_out:,.2f}."
            )

        # 2. Preparar normalización de entradas si fueron suministradas
        denoms_in_by_val: Dict[str, int] = {}
        denoms_in_by_id: Dict[int, int] = {}
        if currency_in and denominations_in:
            curr_in = cls._resolve_currency_obj(currency_in)
            denoms_in_by_val, denoms_in_by_id = cls._normalize_denomination_dict(denominations_in, curr_in)

        # 3. Validación de denominaciones físicas en la caja del turno
        register_inventories = list(
            BanknoteInventory.objects.filter(
                location_type=LocationType.REGISTER,
                cash_register=target_shift.cash_register,
                currency=curr_out,
            ).select_related('denomination')
        )

        denoms_out_by_val: Dict[str, int] = {}
        denoms_out_by_id: Dict[int, int] = {}
        inventory_tracked = False

        if register_inventories:
            inventory_tracked = True
            stock_by_val: Dict[Decimal, int] = {}
            denom_obj_by_val: Dict[Decimal, CurrencyDenomination] = {}
            for inv in register_inventories:
                val = inv.denomination.value.quantize(Decimal('0.01'))
                stock_by_val[val] = stock_by_val.get(val, 0) + inv.quantity
                denom_obj_by_val[val] = inv.denomination

            if denominations_out:
                req_by_val, req_by_id = cls._normalize_denomination_dict(denominations_out, curr_out)
                for val_str, qty_req in req_by_val.items():
                    val_dec = Decimal(val_str).quantize(Decimal('0.01'))
                    qty_avail = stock_by_val.get(val_dec, 0)
                    if qty_avail < qty_req:
                        raise InsufficientCashBalanceError(
                            f"Stock insuficiente de billetes {curr_out.code} {val_str} en caja "
                            f"{target_shift.cash_register.register_code}: solicitado={qty_req}, disponible={qty_avail}."
                        )
                denoms_out_by_val = req_by_val
                denoms_out_by_id = req_by_id
            else:
                has_fractional_denoms = any(v % 1 != 0 for v in stock_by_val.keys())
                target_for_bills = (
                    Decimal(int(amt_out))
                    if (amt_out % 1 != 0 and not has_fractional_denoms)
                    else amt_out
                )
                if target_for_bills > Decimal('0'):
                    plan = cls._compute_denomination_breakdown(stock_by_val, target_for_bills)
                    if plan is None:
                        raise InsufficientCashBalanceError(
                            f"Denominaciones físicas insuficientes en caja {target_shift.cash_register.register_code} "
                            f"para dispensar {curr_out.code} {amt_out:,.2f} en el turno {target_shift.shift_number}."
                        )
                    for val, qty in plan.items():
                        key_str = str(int(val)) if val == int(val) else f"{val:.2f}"
                        denoms_out_by_val[key_str] = qty
                        denom_obj = denom_obj_by_val.get(val.quantize(Decimal('0.01')))
                        if denom_obj:
                            denoms_out_by_id[denom_obj.id] = qty
        else:
            # Respaldo: validar si el turno registró desglose JSON para la divisa de salida
            shift_json_denoms = (target_shift.denominations_breakdown_json or {}).get(curr_out.code)
            if isinstance(shift_json_denoms, dict) and shift_json_denoms:
                stock_by_val = {
                    Decimal(str(k)).quantize(Decimal('0.01')): int(v)
                    for k, v in shift_json_denoms.items()
                    if int(v) > 0
                }
                if denominations_out:
                    req_by_val, _ = cls._normalize_denomination_dict(denominations_out, curr_out)
                    for val_str, qty_req in req_by_val.items():
                        val_dec = Decimal(val_str).quantize(Decimal('0.01'))
                        qty_avail = stock_by_val.get(val_dec, 0)
                        if qty_avail < qty_req:
                            raise InsufficientCashBalanceError(
                                f"Denominación {curr_out.code} {val_str} insuficiente en turno {target_shift.shift_number}: "
                                f"solicitado={qty_req}, disponible={qty_avail}."
                            )
                    denoms_out_by_val = req_by_val
                else:
                    has_fractional = any(v % 1 != 0 for v in stock_by_val.keys())
                    target_for_bills = (
                        Decimal(int(amt_out))
                        if (amt_out % 1 != 0 and not has_fractional)
                        else amt_out
                    )
                    if target_for_bills > Decimal('0'):
                        plan = cls._compute_denomination_breakdown(stock_by_val, target_for_bills)
                        if plan is None:
                            raise InsufficientCashBalanceError(
                                f"Las denominaciones declaradas en el turno {target_shift.shift_number} no permiten "
                                f"entregar {curr_out.code} {amt_out:,.2f}."
                            )
                        denoms_out_by_val = {
                            (str(int(v)) if v == int(v) else f"{v:.2f}"): q
                            for v, q in plan.items()
                        }
            elif denominations_out:
                denoms_out_by_val, denoms_out_by_id = cls._normalize_denomination_dict(denominations_out, curr_out)

        return {
            'available': True,
            'shift': target_shift,
            'register': target_shift.cash_register,
            'currency_out': curr_out,
            'amount_out': amt_out,
            'available_balance': available_balance,
            'resulting_balance': available_balance - amt_out,
            'inventory_tracked': inventory_tracked,
            'denominations_in_by_value': denoms_in_by_val,
            'denominations_in_by_id': denoms_in_by_id,
            'denominations_out_by_value': denoms_out_by_val,
            'denominations_out_by_id': denoms_out_by_id,
        }

    @classmethod
    @transaction.atomic
    def process_cash_payment(
        cls,
        transaction_obj: Union[int, str, Transaction],
        shift: Optional[Union[Any, int, str]] = None,
        cashier: Optional[Any] = None,
        usuario_operador: Optional[Any] = None,
        fecha_pago: Optional[Any] = None,
        concepto: Optional[str] = None,
        denominations_in: Optional[Dict[str, Any]] = None,
        denominations_out: Optional[Dict[str, Any]] = None,
        keycloak_user_id: str = '',
        is_cash_in: Optional[bool] = None,
        is_cash_out: Optional[bool] = None,
        emitir_factura: bool = True,
        is_test: bool = False,
        currency_in: Optional[Currency] = None,
        currency_out: Optional[Currency] = None,
        pasarela_pago: str = 'EFECTIVO',
        referencia_externa: Optional[str] = None,
        prefer_kiosk: bool = False,
    ) -> Transaction:
        """
        Orquesta de forma atómica la liquidación de una operación cambiaria en efectivo (SCRUM-123 / SCRUM-137).

        Vincula el cobro y/o entrega física de dinero con el turno de caja activo (:class:`~apps.cash.models.CashShift`),
        valida previamente la disponibilidad de **saldo y denominaciones físicas** en el turno, genera los
        registros inmutables de :class:`~apps.cash.models.CashMovement` (``MovimientoCaja``) correspondientes a la
        entrada y salida de efectivo, sincroniza el inventario de billetes si está habilitado, transiciona la
        transacción a ``COMPLETADA`` y dispara la emisión de la Factura Electrónica.
        """
        # 1. Resolución e integridad de la Transacción Cambiaria
        if isinstance(transaction_obj, Transaction):
            tx_id = transaction_obj.id
        else:
            try:
                tx_id = int(transaction_obj)
            except (ValueError, TypeError):
                raise ValidationError({'transaction': f'Identificador de transacción inválido: {transaction_obj}.'})

        try:
            tx = (
                Transaction.objects.select_for_update()
                .select_related('cliente', 'base_currency', 'target_currency', 'medio_pago_origen', 'medio_acreditacion_destino')
                .get(id=tx_id)
            )
        except Transaction.DoesNotExist:
            raise ValidationError({'transaction': f'No se encontró la transacción cambiaria especificada: {transaction_obj}.'})

        # Validación de estados previos
        if tx.estado == Transaction.Estado.COMPLETADA:
            raise ValidationError({
                'estado': f'La transacción {tx.codigo_referencia} ya se encuentra COMPLETADA.'
            })

        if tx.estado == Transaction.Estado.CANCELADA:
            raise ValidationError({
                'estado': f'No es posible procesar el pago de la transacción {tx.codigo_referencia} porque se encuentra CANCELADA.'
            })

        if tx.estado != Transaction.Estado.PENDIENTE:
            raise ValidationError({
                'estado': f'La transacción {tx.codigo_referencia} se encuentra en estado "{tx.get_estado_display()}" y no admite confirmación de pago en efectivo.'
            })

        # 2. Resolución del Turno de Caja y bloqueo pesimista
        from apps.cash.models import CashShift
        from apps.cash.services import CashService
        from apps.cash.inventory_models import BanknoteInventory, LocationType
        from apps.cash.inventory_services import InventoryService

        candidate_cashier = cashier or usuario_operador or getattr(tx, 'usuario', None)
        target_shift = cls.resolve_active_cash_shift(
            shift=shift,
            cashier=candidate_cashier,
            prefer_kiosk=prefer_kiosk,
        )
        target_shift = (
            CashShift.objects.select_for_update()
            .select_related('cash_register', 'cashier')
            .get(pk=target_shift.pk)
        )

        effective_cashier = candidate_cashier or target_shift.cashier
        effective_keycloak_id = (
            keycloak_user_id
            or getattr(effective_cashier, 'keycloak_id', '')
            or getattr(effective_cashier, 'keycloak_user_id', '')
            or ''
        )

        # 3. Determinación de flujos y divisas
        medio_pago = getattr(tx, 'medio_pago_origen', None)
        medio_rec = getattr(tx, 'medio_acreditacion_destino', None)
        tipo_pago = getattr(medio_pago, 'tipo_medio', None) or getattr(medio_pago, 'tipo_instrumento', None)
        tipo_rec = getattr(medio_rec, 'tipo_medio', None) or getattr(medio_rec, 'tipo_instrumento', None)
        rec_account = str(getattr(medio_rec, 'numero_cuenta', '') or '').upper()
        is_counter_rec = (
            tipo_rec == 'EFECTIVO'
            or medio_rec is None
            or rec_account.startswith(('EFECTIVO', 'VENTANILLA', 'CAJA', 'KIOSK'))
        )

        calc_in = is_cash_in if is_cash_in is not None else (tipo_pago == 'EFECTIVO' or medio_pago is None)
        calc_out = is_cash_out if is_cash_out is not None else is_counter_rec

        if not calc_in and not calc_out:
            calc_in = True
            calc_out = True

        # Propagar pasarela antes de asentar movimientos para trazabilidad del canal (ej. [Kiosco])
        if pasarela_pago:
            tx.pasarela_pago = pasarela_pago

        eff_currency_in = currency_in or tx.base_currency
        eff_currency_out = currency_out or tx.target_currency

        # 4. Pre-validación obligatoria de saldo y denominaciones en TurnoCaja (SCRUM-137)
        availability: Optional[Dict[str, Any]] = None
        if calc_out and eff_currency_out:
            availability = cls.check_cash_shift_availability(
                shift=target_shift,
                currency_out=eff_currency_out,
                amount_out=tx.monto_destino,
                currency_in=eff_currency_in if calc_in else None,
                amount_in=tx.monto_origen if calc_in else None,
                denominations_in=denominations_in,
                denominations_out=denominations_out,
                cashier=effective_cashier,
            )

        effective_denom_in = (
            denominations_in
            or (availability['denominations_in_by_value'] if availability and availability['denominations_in_by_value'] else None)
        )
        effective_denom_out = (
            denominations_out
            or (availability['denominations_out_by_value'] if availability and availability['denominations_out_by_value'] else None)
        )

        # 5. Asentamiento atómico de MovimientoCaja (Ingreso y Egreso)
        movements = CashService.register_transaction_cash(
            shift=target_shift,
            transaction=tx,
            cashier=effective_cashier,
            keycloak_user_id=effective_keycloak_id,
            is_cash_in=calc_in,
            is_cash_out=calc_out,
            denominations_in=effective_denom_in,
            denominations_out=effective_denom_out,
            currency_in=eff_currency_in,
            currency_out=eff_currency_out,
        )

        # 5.1. Sincronización de inventario físico por denominaciones si la caja lo administra
        if availability and availability.get('inventory_tracked'):
            denom_out_ids = availability.get('denominations_out_by_id') or {}
            denom_in_ids = availability.get('denominations_in_by_id') or {}
            if denom_out_ids or denom_in_ids:
                InventoryService.register_exchange_operation(
                    shift=target_shift,
                    currency_in=eff_currency_in,
                    denomination_in_amounts=denom_in_ids,
                    currency_out=eff_currency_out,
                    denomination_out_amounts=denom_out_ids,
                    performed_by=effective_cashier,
                    transaction=tx,
                    keycloak_id=effective_keycloak_id,
                )
        elif calc_in and denominations_in and eff_currency_in:
            has_reg_inv = BanknoteInventory.objects.filter(
                location_type=LocationType.REGISTER,
                cash_register=target_shift.cash_register,
                currency=eff_currency_in,
            ).exists()
            if has_reg_inv:
                _, denom_in_ids = cls._normalize_denomination_dict(denominations_in, eff_currency_in)
                if denom_in_ids:
                    InventoryService.register_exchange_operation(
                        shift=target_shift,
                        currency_in=eff_currency_in,
                        denomination_in_amounts=denom_in_ids,
                        currency_out=eff_currency_out or eff_currency_in,
                        denomination_out_amounts={},
                        performed_by=effective_cashier,
                        transaction=tx,
                        keycloak_id=effective_keycloak_id,
                    )

        # 6. Transición del estado de la Transacción Cambiaria a COMPLETADA
        payment_time = fecha_pago or timezone.now()
        ref_pago = referencia_externa or f"CASH-{target_shift.cash_register.register_code}-{tx.id}"
        glosa = concepto or f"Cobro y liquidación en efectivo procesados en turno #{target_shift.shift_number} (Caja {target_shift.cash_register.register_code})."

        if tx.observaciones:
            tx.observaciones = f"{tx.observaciones}\n{glosa}".strip()
        else:
            tx.observaciones = glosa

        tx.mark_as_completed(
            user=effective_cashier if not tx.usuario else tx.usuario,
            fecha_pago=payment_time,
            referencia_externa=ref_pago,
            pasarela=pasarela_pago,
            save=True,
        )

        # 7. Disparo atómico de la Facturación Electrónica (SIFEN / KuDE)
        if emitir_factura:
            cls.emit_invoice_for_transaction(tx, is_test=is_test)

        logger.info(
            "Transacción cambiaria %s liquidada en efectivo exitosamente (Turno %s, Movimientos: %d, Factura emitir=%s).",
            tx.codigo_referencia,
            target_shift.shift_number,
            len(movements),
            emitir_factura,
        )
        return tx

    @classmethod
    def emit_invoice_for_transaction(
        cls,
        tx: Transaction,
        is_test: bool = False,
    ) -> Dict[str, Any]:
        """
        Emite y persiste de manera resiliente la Factura Electrónica (SIFEN y KuDE)
        para una transacción liquidada (SCRUM-142 / SCRUM-143).

        - Utiliza ``get_invoice_provider()`` (``MockInvoiceProvider`` por defecto, o
          ``FacturaSeguraProvider`` si ``FACTURA_SEGURA_LIVE_ENABLED=True``).
        - Aísla cada intento de persistencia dentro de savepoints ``transaction.atomic()``
          para que una falla de red, cuota o integridad nunca envenene la transacción DB externa.
        - Si la API real de FacturaSegura falla o no responde, liquida la operación igualmente,
          registra la factura en estado ``CONTINGENCIA`` y encola el reintento en
          ``InvoiceRetryQueue`` mediante ``InvoiceContingencyService`` (SCRUM-143).
        - En modo local simulado (``FACTURA_SEGURA_LIVE_ENABLED=False``), realiza fallback
          inmediato a ``MockInvoiceProvider`` sin propagar errores de conexión al cliente Kiosco.
        """
        from django.conf import settings
        from apps.invoicing.models import FacturaElectronica
        from apps.invoicing.providers import FacturaSeguraProvider, MockInvoiceProvider, get_invoice_provider
        from apps.invoicing.services import InvoiceContingencyService, InvoiceService
        from .kude_service import KudeService

        factura_sifen = FacturaElectronica.objects.filter(transaction=tx).first()
        used_fallback = False
        fallback_reason = ''
        en_contingencia = bool(factura_sifen and factura_sifen.estado_sifen == FacturaElectronica.EstadoSifen.CONTINGENCIA)
        retry_queue_entry = None

        if not factura_sifen:
            provider = get_invoice_provider()
            is_live_provider = isinstance(provider, FacturaSeguraProvider) or bool(
                getattr(settings, 'FACTURA_SEGURA_LIVE_ENABLED', False)
            )
            try:
                with transaction.atomic():
                    invoice_response = provider.emitir_factura(tx, is_test=is_test)
                    factura_sifen, _ = InvoiceService.get_or_create_for_transaction(tx, invoice_response)
            except Exception as exc:
                fallback_reason = str(exc)
                used_fallback = True
                if is_live_provider:
                    logger.warning(
                        "SCRUM-143: Falló emisión real SIFEN con %s para %s (%s). Activando CONTINGENCIA y cola de reintentos.",
                        provider.__class__.__name__,
                        tx.codigo_referencia,
                        exc,
                    )
                    try:
                        with transaction.atomic():
                            factura_sifen, retry_queue_entry = InvoiceContingencyService.register_contingency(
                                tx,
                                error_message=fallback_reason,
                                es_simulada=False,
                            )
                            en_contingencia = True
                    except Exception as cont_exc:
                        logger.warning(
                            "Falla al registrar contingencia SIFEN para %s: %s",
                            tx.codigo_referencia,
                            cont_exc,
                        )
                else:
                    logger.warning(
                        "Falla en emisión SIFEN con %s para %s (%s). Aplicando respaldo MockInvoiceProvider.",
                        provider.__class__.__name__,
                        tx.codigo_referencia,
                        exc,
                    )
                    try:
                        with transaction.atomic():
                            mock_provider = MockInvoiceProvider()
                            mock_resp = mock_provider.emitir_factura(tx, is_test=is_test)
                            if FacturaElectronica.objects.filter(cdc=mock_resp.cdc).exists():
                                from apps.invoicing.calculators import generate_cdc
                                from apps.invoicing.providers.mock import build_de_payload_from_transaction
                                import uuid as _uuid

                                de_data = build_de_payload_from_transaction(tx, est='001', pun_exp='001', use_configured_range=False)
                                de_data['CDC'] = generate_cdc(
                                    tipo_documento='01',
                                    ruc_emisor=de_data['dRucEm'],
                                    dv_emisor=de_data['dDVEmi'],
                                    establecimiento=de_data['dEst'],
                                    punto_expedicion=de_data['dPunExp'],
                                    numero_documento=de_data['dNumDoc'],
                                    codigo_seguridad=str(_uuid.uuid4().int % 1_000_000_000).zfill(9),
                                )
                                mock_resp = mock_provider.generar_de(de_data, is_test=is_test)
                            factura_sifen, _ = InvoiceService.get_or_create_for_transaction(tx, mock_resp)
                    except Exception as mock_exc:
                        logger.warning(
                            "Falla secundaria al persistir FacturaElectronica simulada para %s: %s",
                            tx.codigo_referencia,
                            mock_exc,
                        )

        electronic_invoice = None
        try:
            with transaction.atomic():
                electronic_invoice = KudeService.get_or_create_invoice(tx)
        except Exception as kude_exc:
            logger.warning(
                "Falla al generar ElectronicInvoice KuDE para %s: %s",
                tx.codigo_referencia,
                kude_exc,
            )

        return {
            'factura_sifen': factura_sifen,
            'electronic_invoice': electronic_invoice,
            'used_fallback': used_fallback,
            'fallback_reason': fallback_reason,
            'en_contingencia': en_contingencia,
            'retry_queue_entry': retry_queue_entry,
            'es_simulada': bool(getattr(factura_sifen, 'es_simulada', True)),
        }


from .analytics import TransactionAnalyticsService  # noqa: E402, F401
