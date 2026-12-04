"""
Servicio de persistencia de Facturas Electrónicas SIFEN (SCRUM-118).

Encapsula la lógica de creación y actualización del modelo FacturaElectronica,
coordinando los datos provenientes de los proveedores (MockInvoiceProvider /
FacturaSeguraProvider) con la capa de persistencia de Django.

Uso típico::

    from apps.invoicing.services import InvoiceService
    from apps.invoicing.providers import get_invoice_provider

    provider = get_invoice_provider()
    response = provider.emitir_factura(transaction)
    factura = InvoiceService.create_from_response(transaction, response)
"""

import logging
from decimal import Decimal
from typing import Any, Dict, Optional, Tuple
import uuid

from django.db import transaction as db_transaction
from django.utils import timezone

from apps.invoicing.models import FacturaElectronica, InvoiceRetryQueue
from apps.invoicing.types import InvoiceResponse, StatusResponse

logger = logging.getLogger(__name__)


class InvoiceService:
    """
    Servicio de dominio para la gestión del ciclo de vida de Facturas Electrónicas SIFEN.

    Todos los métodos son ``@classmethod`` para facilitar su uso sin instanciación
    y para mantener la cohesión con el modelo ``FacturaElectronica``.
    """

    @classmethod
    def create_from_response(
        cls,
        transaction,
        invoice_response: InvoiceResponse,
    ) -> FacturaElectronica:
        """
        Crea y persiste un registro ``FacturaElectronica`` a partir de la respuesta
        de un proveedor SIFEN (MockInvoiceProvider o FacturaSeguraProvider).

        Guarda además los archivos físicos XML firmado y KuDE PDF si están presentes
        en la respuesta.

        Args:
            transaction: Instancia de ``transactions.Transaction`` ya liquidada.
            invoice_response: Objeto ``InvoiceResponse`` retornado por el proveedor.

        Returns:
            Instancia ``FacturaElectronica`` creada y guardada en BD.

        Raises:
            ValueError: Si ya existe una FacturaElectronica para esta transacción.
        """
        # Derivar número de factura desde la respuesta
        numero = invoice_response.numero_factura or ''

        # Intentar extraer datos del cliente desde la transacción
        ruc_receptor = ''
        razon_social_receptor = ''
        monto_total = Decimal('0')
        moneda = 'PYG'

        try:
            cliente = transaction.cliente
            ruc_receptor = getattr(cliente, 'documento_ruc', '') or ''
            razon_social_receptor = getattr(cliente, 'nombre', '') or ''
        except AttributeError:
            logger.warning(
                'InvoiceService: no se pudo leer cliente de la transacción %s',
                getattr(transaction, 'id', '?'),
            )

        try:
            monto_total = Decimal(str(getattr(transaction, 'monto_destino', 0) or 0))
            moneda = getattr(transaction.target_currency, 'code', 'PYG') or 'PYG'
        except (AttributeError, TypeError, Exception):
            pass

        with db_transaction.atomic():
            factura = FacturaElectronica(
                transaction=transaction,
                cdc=invoice_response.cdc[:44],
                numero_factura=numero[:20],
                ruc_receptor=ruc_receptor[:20],
                razon_social_receptor=razon_social_receptor[:255],
                monto_total=monto_total,
                moneda=moneda[:5],
                estado_sifen=cls._map_estado(invoice_response.estado_sifen),
                descripcion_sifen=(invoice_response.desc_sifen or '')[:255],
                protocolo_autorizacion=(invoice_response.protocolo or '')[:100],
                respuesta_sifen_raw=invoice_response.to_dict(),
                es_simulada=invoice_response.es_simulada,
            )

            # Persistir XML firmado y archivo físico
            if invoice_response.xml_firmado:
                factura.save_xml_content(
                    invoice_response.xml_firmado,
                    filename=f"sifen_{invoice_response.cdc}.xml",
                )

            # Persistir KuDE PDF
            if invoice_response.kude_pdf_bytes:
                factura.save_pdf_content(
                    invoice_response.kude_pdf_bytes,
                    filename=f"kude_{invoice_response.cdc}.pdf",
                )

            # Guardar el QR si disponible
            if hasattr(invoice_response, 'qr_data') and invoice_response.qr_data:
                factura.qr_data = invoice_response.qr_data

            factura.save()

        logger.info(
            'InvoiceService: FacturaElectronica creada — CDC=%s, numero=%s, tx=%s',
            factura.cdc,
            factura.numero_factura,
            getattr(transaction, 'id', '?'),
        )
        return factura

    @classmethod
    def update_estado(
        cls,
        cdc: str,
        status_response: StatusResponse,
    ) -> FacturaElectronica:
        """
        Actualiza el estado SIFEN de una ``FacturaElectronica`` existente
        a partir de la respuesta de consulta del proveedor.

        Args:
            cdc: Código de Control de 44 dígitos de la factura a actualizar.
            status_response: Objeto ``StatusResponse`` del proveedor.

        Returns:
            Instancia ``FacturaElectronica`` actualizada.

        Raises:
            FacturaElectronica.DoesNotExist: Si no existe el CDC.
        """
        with db_transaction.atomic():
            factura = FacturaElectronica.objects.select_for_update().get(cdc=cdc)

            nuevo_estado = cls._map_estado(status_response.estado_sifen)
            factura.estado_sifen = nuevo_estado
            factura.descripcion_sifen = status_response.desc_sifen or ''
            factura.respuesta_sifen_raw = status_response.to_dict()

            factura.save(update_fields=[
                'estado_sifen',
                'descripcion_sifen',
                'respuesta_sifen_raw',
                'updated_at',
            ])

        logger.info(
            'InvoiceService: estado actualizado — CDC=%s, nuevo_estado=%s',
            cdc,
            factura.estado_sifen,
        )
        return factura

    @classmethod
    def get_or_create_for_transaction(
        cls,
        transaction,
        invoice_response: InvoiceResponse,
    ) -> tuple:
        """
        Obtiene o crea de forma idempotente una ``FacturaElectronica`` para la
        transacción dada. Si ya existe (por ``transaction__id``), retorna la existente.

        Args:
            transaction: Instancia ``transactions.Transaction``.
            invoice_response: Respuesta del proveedor para usar en caso de creación.

        Returns:
            Tupla ``(FacturaElectronica, created: bool)``.
        """
        try:
            factura = FacturaElectronica.objects.get(transaction=transaction)
            return factura, False
        except FacturaElectronica.DoesNotExist:
            factura = cls.create_from_response(transaction, invoice_response)
            return factura, True

    # -------------------------------------------------------------------------
    # Helpers privados
    # -------------------------------------------------------------------------

    @staticmethod
    def _map_estado(estado_raw: str) -> str:
        """
        Mapea el string de estado recibido del proveedor al valor interno
        del ``EstadoSifen`` TextChoices del modelo.

        Los providers pueden retornar valores como ``'Aprobado'``, ``'APROBADO'``,
        ``EstadoSifenEnum.APROBADO.value``, etc. Este método normaliza todos esos casos.
        """
        if not estado_raw:
            return FacturaElectronica.EstadoSifen.EMITIDO

        mapping = {
            # Valores en español (StatusResponse de MockInvoiceProvider)
            'aprobado': FacturaElectronica.EstadoSifen.APROBADO,
            'aprobado con observación': FacturaElectronica.EstadoSifen.APROBADO_OBS,
            'aprobado con observacion': FacturaElectronica.EstadoSifen.APROBADO_OBS,
            'rechazado': FacturaElectronica.EstadoSifen.RECHAZADO,
            'cancelado': FacturaElectronica.EstadoSifen.CANCELADO,
            'inutilizado': FacturaElectronica.EstadoSifen.INUTILIZADO,
            'verificar datos': FacturaElectronica.EstadoSifen.VERIFICAR_DATOS,
            'emitido': FacturaElectronica.EstadoSifen.EMITIDO,
            'enviado a sifen': FacturaElectronica.EstadoSifen.ENVIADO_A_SIFEN,
            'error sifen': FacturaElectronica.EstadoSifen.ERROR_SIFEN,
            'contingencia': FacturaElectronica.EstadoSifen.CONTINGENCIA,
            'en contingencia': FacturaElectronica.EstadoSifen.CONTINGENCIA,
        }

        # Intentar match directo con los valores internos del TextChoices
        valid_choices = {c[0] for c in FacturaElectronica.EstadoSifen.choices}
        if estado_raw in valid_choices:
            return estado_raw

        # Normalizar a minúsculas para el mapeo
        return mapping.get(estado_raw.lower(), FacturaElectronica.EstadoSifen.EMITIDO)


class InvoiceContingencyService:
    """
    Servicio de contingencia tributaria y cola de reintentos SIFEN (SCRUM-143).

    Cuando la API real de Factura Segura no responde o rechaza la conexión:
    1. Permite que la operación cambiaria en efectivo y su asentamiento en caja finalicen sin bloqueo.
    2. Registra el comprobante en estado ``CONTINGENCIA`` con emisión tipo 2 y CDC provisional válido.
    3. Encola el reenvío en :class:`InvoiceRetryQueue` con backoff exponencial para posterior sincronización.
    """

    @classmethod
    def register_contingency(
        cls,
        transaction,
        *,
        error_message: str = '',
        payload_snapshot: Optional[Dict[str, Any]] = None,
        max_attempts: int = 5,
        es_simulada: bool = False,
    ) -> Tuple[FacturaElectronica, InvoiceRetryQueue]:
        """
        Registra o actualiza una factura en estado ``CONTINGENCIA`` y la encola para reintento.
        """
        from apps.invoicing.calculators import generate_cdc
        from apps.invoicing.providers.mock import (
            MockInvoiceProvider,
            build_de_payload_from_transaction,
        )

        with db_transaction.atomic():
            existing = FacturaElectronica.objects.select_for_update().filter(transaction=transaction).first()
            if existing and existing.is_aprobado:
                queue_entry, _ = InvoiceRetryQueue.objects.get_or_create(
                    factura=existing,
                    defaults={
                        'transaction': transaction,
                        'status': InvoiceRetryQueue.EstadoCola.SINCRONIZADA,
                        'resolved_at': timezone.now(),
                    },
                )
                return existing, queue_entry

            de_data = payload_snapshot or build_de_payload_from_transaction(
                transaction,
                doc_type='1',
                use_configured_range=False,
            )
            de_data['iTipEmi'] = '2'  # Contingencia SIFEN
            if not de_data.get('CDC') or len(str(de_data.get('CDC'))) != 44:
                de_data['CDC'] = generate_cdc(
                    tipo_documento='01',
                    ruc_emisor=de_data.get('dRucEm', '80012345'),
                    dv_emisor=de_data.get('dDVEmi', '7'),
                    establecimiento=de_data.get('dEst', '001'),
                    punto_expedicion=de_data.get('dPunExp', '001'),
                    numero_documento=de_data.get('dNumDoc', '0000001'),
                    tipo_emision='2',
                    codigo_seguridad=str(uuid.uuid4().int % 1_000_000_000).zfill(9),
                )

            mock_helper = MockInvoiceProvider()
            local_resp = mock_helper.generar_de(de_data, is_test=True)
            while FacturaElectronica.objects.filter(cdc=local_resp.cdc).exclude(transaction=transaction).exists():
                de_data['CDC'] = generate_cdc(
                    tipo_documento='01',
                    ruc_emisor=de_data.get('dRucEm', '80012345'),
                    dv_emisor=de_data.get('dDVEmi', '7'),
                    establecimiento=de_data.get('dEst', '001'),
                    punto_expedicion=de_data.get('dPunExp', '001'),
                    numero_documento=de_data.get('dNumDoc', '0000001'),
                    tipo_emision='2',
                    codigo_seguridad=str(uuid.uuid4().int % 1_000_000_000).zfill(9),
                )
                local_resp = mock_helper.generar_de(de_data, is_test=True)

            ruc_receptor = str(getattr(getattr(transaction, 'cliente', None), 'documento_ruc', '') or '')[:20]
            razon_social = str(getattr(getattr(transaction, 'cliente', None), 'nombre', '') or '')[:255]
            monto_total = Decimal(str(getattr(transaction, 'monto_destino', 0) or 0))
            moneda = str(getattr(getattr(transaction, 'target_currency', None), 'code', 'PYG') or 'PYG')[:5]
            desc = (f"CONTINGENCIA SIFEN: {error_message}" if error_message else "Emitida en contingencia pendiente de sincronización SIFEN.")[:255]

            if existing:
                factura = existing
                factura.estado_sifen = FacturaElectronica.EstadoSifen.CONTINGENCIA
                factura.descripcion_sifen = desc
                factura.es_simulada = es_simulada
                if not factura.xml_firmado and local_resp.xml_firmado:
                    factura.save_xml_content(local_resp.xml_firmado, filename=f"sifen_cont_{factura.cdc}.xml")
                if not factura.archivo_pdf and local_resp.kude_pdf_bytes:
                    factura.save_pdf_content(local_resp.kude_pdf_bytes, filename=f"kude_cont_{factura.cdc}.pdf")
                factura.save()
            else:
                factura = FacturaElectronica(
                    transaction=transaction,
                    cdc=local_resp.cdc[:44],
                    numero_factura=(local_resp.numero_factura or '')[:20],
                    ruc_receptor=ruc_receptor,
                    razon_social_receptor=razon_social,
                    monto_total=monto_total,
                    moneda=moneda,
                    estado_sifen=FacturaElectronica.EstadoSifen.CONTINGENCIA,
                    descripcion_sifen=desc,
                    protocolo_autorizacion=f"CONT-{timezone.now().strftime('%Y%m%d%H%M%S')}",
                    respuesta_sifen_raw={
                        'contingency': True,
                        'error': error_message,
                        'de_payload': de_data,
                    },
                    qr_data=local_resp.qr_data,
                    es_simulada=es_simulada,
                )
                if local_resp.xml_firmado:
                    factura.save_xml_content(local_resp.xml_firmado, filename=f"sifen_cont_{factura.cdc}.xml")
                if local_resp.kude_pdf_bytes:
                    factura.save_pdf_content(local_resp.kude_pdf_bytes, filename=f"kude_cont_{factura.cdc}.pdf")
                factura.save()

            queue_entry, _ = InvoiceRetryQueue.objects.update_or_create(
                factura=factura,
                defaults={
                    'transaction': transaction,
                    'status': InvoiceRetryQueue.EstadoCola.PENDIENTE,
                    'max_attempts': max(1, int(max_attempts)),
                    'next_retry_at': timezone.now(),
                    'last_error': error_message[:2000],
                    'payload_snapshot': de_data,
                },
            )

        logger.warning(
            "SCRUM-143: Factura %s (tx=%s) registrada en CONTINGENCIA y encolada en InvoiceRetryQueue #%s.",
            factura.numero_factura,
            getattr(transaction, 'codigo_referencia', getattr(transaction, 'id', '?')),
            queue_entry.pk,
        )
        return factura, queue_entry

    @classmethod
    def sync_contingency_invoice(
        cls,
        factura: FacturaElectronica,
        *,
        provider: Optional[Any] = None,
        is_test: bool = False,
    ) -> Tuple[bool, str]:
        """
        Reintenta emitir y sincronizar una factura en ``CONTINGENCIA`` contra el proveedor SIFEN.
        Actualiza tanto ``FacturaElectronica`` como ``ElectronicInvoice`` y ``InvoiceRetryQueue``.
        """
        from apps.invoicing.providers import get_invoice_provider

        active_provider = provider or get_invoice_provider()
        now = timezone.now()

        with db_transaction.atomic():
            locked_factura = (
                FacturaElectronica.objects.select_for_update()
                .select_related('transaction', 'transaction__cliente', 'transaction__target_currency')
                .get(pk=factura.pk)
            )
            queue_entry, _ = InvoiceRetryQueue.objects.select_for_update().get_or_create(
                factura=locked_factura,
                defaults={
                    'transaction': locked_factura.transaction,
                    'status': InvoiceRetryQueue.EstadoCola.PENDIENTE,
                },
            )

            if locked_factura.is_aprobado and queue_entry.status == InvoiceRetryQueue.EstadoCola.SINCRONIZADA:
                return True, 'La factura ya fue sincronizada previamente.'

            queue_entry.status = InvoiceRetryQueue.EstadoCola.PROCESANDO
            queue_entry.attempts += 1
            queue_entry.last_attempt_at = now
            queue_entry.save(update_fields=['status', 'attempts', 'last_attempt_at', 'updated_at'])

            try:
                with db_transaction.atomic():
                    resp = active_provider.emitir_factura(locked_factura.transaction, is_test=is_test)
                    nuevo_estado = InvoiceService._map_estado(resp.estado_sifen)
                    locked_factura.cdc = resp.cdc[:44]
                    if resp.numero_factura:
                        locked_factura.numero_factura = resp.numero_factura[:20]
                    locked_factura.estado_sifen = nuevo_estado
                    locked_factura.descripcion_sifen = (resp.desc_sifen or '0260 - Aprobado')[:255]
                    locked_factura.protocolo_autorizacion = (resp.protocolo or locked_factura.protocolo_autorizacion)[:100]
                    locked_factura.respuesta_sifen_raw = resp.to_dict()
                    locked_factura.es_simulada = resp.es_simulada
                    if resp.qr_data:
                        locked_factura.qr_data = resp.qr_data
                    if resp.xml_firmado:
                        locked_factura.save_xml_content(resp.xml_firmado, filename=f"sifen_{locked_factura.cdc}.xml")
                    if resp.kude_pdf_bytes:
                        locked_factura.save_pdf_content(resp.kude_pdf_bytes, filename=f"kude_{locked_factura.cdc}.pdf")
                    locked_factura.save()

                    cls._sync_legacy_electronic_invoice(locked_factura)

                queue_entry.status = InvoiceRetryQueue.EstadoCola.SINCRONIZADA
                queue_entry.last_error = ''
                queue_entry.resolved_at = timezone.now()
                queue_entry.save(update_fields=['status', 'last_error', 'resolved_at', 'updated_at'])

                logger.info(
                    "SCRUM-143: Contingencia sincronizada exitosamente para factura %s -> CDC=%s (%s).",
                    locked_factura.numero_factura,
                    locked_factura.cdc,
                    locked_factura.estado_sifen,
                )
                return True, f"Sincronizada con estado {locked_factura.get_estado_sifen_display()}."
            except Exception as exc:
                err_msg = str(exc)
                queue_entry.last_error = err_msg[:2000]
                if queue_entry.attempts >= queue_entry.max_attempts:
                    queue_entry.status = InvoiceRetryQueue.EstadoCola.AGOTADA
                else:
                    queue_entry.status = InvoiceRetryQueue.EstadoCola.PENDIENTE
                    queue_entry.next_retry_at = queue_entry.compute_next_retry()
                queue_entry.save(update_fields=['status', 'last_error', 'next_retry_at', 'updated_at'])

                logger.warning(
                    "SCRUM-143: Falló reintento %d/%d para factura %s: %s",
                    queue_entry.attempts,
                    queue_entry.max_attempts,
                    locked_factura.numero_factura,
                    err_msg,
                )
                return False, err_msg

    @classmethod
    def process_retry_queue(
        cls,
        *,
        limit: int = 20,
        force_due: bool = False,
        provider: Optional[Any] = None,
        is_test: bool = False,
    ) -> Dict[str, int]:
        """
        Procesa en lote las facturas en cola de contingencia listas para reintento.
        """
        qs = InvoiceRetryQueue.objects.filter(
            status=InvoiceRetryQueue.EstadoCola.PENDIENTE,
        ).select_related('factura')
        if not force_due:
            qs = qs.filter(next_retry_at__lte=timezone.now())

        entries = list(qs.order_by('next_retry_at', 'id')[:limit])
        stats = {'processed': 0, 'succeeded': 0, 'failed': 0, 'exhausted': 0}

        for entry in entries:
            stats['processed'] += 1
            ok, _ = cls.sync_contingency_invoice(entry.factura, provider=provider, is_test=is_test)
            if ok:
                stats['succeeded'] += 1
            else:
                stats['failed'] += 1
                entry.refresh_from_db()
                if entry.status == InvoiceRetryQueue.EstadoCola.AGOTADA:
                    stats['exhausted'] += 1

        return stats

    @staticmethod
    def _sync_legacy_electronic_invoice(factura: FacturaElectronica) -> None:
        """Sincroniza ElectronicInvoice (KuDE legado) tras resolver una contingencia."""
        try:
            from transactions.models import ElectronicInvoice
            legacy = ElectronicInvoice.objects.filter(transaction=factura.transaction).first()
            if not legacy:
                return
            legacy.cdc = factura.cdc[:44]
            legacy.numero_factura = factura.numero_factura[:20]
            legacy.protocolo_autorizacion = factura.protocolo_autorizacion[:50]
            if factura.xml_firmado:
                legacy.xml_firmado = factura.xml_firmado
            if factura.qr_data:
                legacy.qr_data = factura.qr_data
            if factura.is_aprobado:
                legacy.estado = ElectronicInvoice.EstadoSifen.APROBADO
            elif factura.is_contingencia:
                legacy.estado = ElectronicInvoice.EstadoSifen.CONTINGENCIA
            legacy.save()
        except Exception as exc:
            logger.warning("No se pudo sincronizar ElectronicInvoice legado: %s", exc)

