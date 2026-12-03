"""
Módulo de Inteligencia Financiera y Reportes Analíticos de Transacciones (SCRUM-151).

Provee el servicio :class:`TransactionAnalyticsService` y el generador de reportes PDF
:class:`TransactionReportPdfGenerator` para calcular volumen operado, margen de spread
obtenido, comisiones por segmento, distribución por divisa, sucursal/caja y serie
temporal diaria, además de exportación estructurada a CSV y PDF.
"""

from collections import defaultdict
import csv
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
import io
from typing import Any, Dict, List, Optional, Tuple

from django.db.models import F, Q, QuerySet
from django.db.models.functions import Coalesce
from django.utils import timezone
from django.utils.dateparse import parse_date

from apps.cash.models import CashRegister
from customers.models import Cliente
from rates.models import Currency, ExchangeRate, SegmentCommission
from transactions.kude_pdf import _escape_pdf_text
from transactions.models import Transaction


DECIMAL_ZERO = Decimal('0.00')
DECIMAL_TWO = Decimal('0.01')
DECIMAL_RATE = Decimal('0.000001')

PERIOD_CHOICES: Tuple[Tuple[str, str], ...] = (
    ('all', 'Todo el historial'),
    ('7d', 'Últimos 7 días'),
    ('30d', 'Últimos 30 días'),
    ('90d', 'Últimos 90 días'),
    ('1y', 'Último año'),
)

PERIOD_DAYS_MAP: Dict[str, int] = {
    '7d': 7,
    '30d': 30,
    '90d': 90,
    '1y': 365,
}


class TransactionReportPdfGenerator:
    """
    Generador nativo PDF-1.4 para reportes ejecutivos de transacciones y rentabilidad cambiaria.
    """

    @staticmethod
    def _fmt_pyg(value: Decimal) -> str:
        rounded = Decimal(value or DECIMAL_ZERO).quantize(Decimal('1'), rounding=ROUND_HALF_UP)
        sign = '-' if rounded < 0 else ''
        digits = f"{abs(int(rounded)):,}".replace(',', '.')
        return f"Gs. {sign}{digits}"

    @staticmethod
    def _fmt_num(value: Decimal, decimals: int = 2) -> str:
        q = Decimal('10') ** (-max(0, int(decimals)))
        d = Decimal(value or DECIMAL_ZERO).quantize(q, rounding=ROUND_HALF_UP)
        sign = '-' if d < 0 else ''
        raw = str(abs(d))
        if '.' in raw:
            int_part, dec_part = raw.split('.', 1)
        else:
            int_part, dec_part = raw, ''
        int_fmt = f"{int(int_part):,}".replace(',', '.')
        if decimals > 0:
            dec_part = dec_part.ljust(decimals, '0')[:decimals]
            return f"{sign}{int_fmt},{dec_part}"
        return f"{sign}{int_fmt}"

    @classmethod
    def generate_pdf(cls, report: Dict[str, Any]) -> bytes:
        """
        Genera el documento binario PDF con KPIs, desglose por segmento, pares,
        sucursales y muestra de operaciones analizadas.
        """
        width, height = 595.28, 841.89
        stream_lines: List[str] = []

        def add_rect(
            x: float,
            y: float,
            w: float,
            h: float,
            fill_color: Optional[Tuple[float, float, float]] = None,
            stroke_color: Optional[Tuple[float, float, float]] = None,
            line_width: float = 0.8,
        ) -> None:
            if fill_color:
                stream_lines.append(f"{fill_color[0]:.3f} {fill_color[1]:.3f} {fill_color[2]:.3f} rg")
                stream_lines.append(f"{x:.2f} {y:.2f} {w:.2f} {h:.2f} re f")
            if stroke_color:
                stream_lines.append(f"{stroke_color[0]:.3f} {stroke_color[1]:.3f} {stroke_color[2]:.3f} RG")
                stream_lines.append(f"{line_width:.2f} w")
                stream_lines.append(f"{x:.2f} {y:.2f} {w:.2f} {h:.2f} re S")

        def add_text(
            text: str,
            x: float,
            y: float,
            font: str = 'F1',
            size: float = 9.0,
            color: Tuple[float, float, float] = (0.1, 0.12, 0.18),
        ) -> None:
            stream_lines.append(f"{color[0]:.3f} {color[1]:.3f} {color[2]:.3f} rg")
            stream_lines.append(
                f"BT /{font} {size:.1f} Tf {x:.2f} {y:.2f} Td ({_escape_pdf_text(str(text))}) Tj ET"
            )

        kpis = report['kpis']
        filters = report['filters']
        generated_str = timezone.localtime(timezone.now()).strftime('%d/%m/%Y %H:%M')

        # Marco y encabezado
        add_rect(20, 20, width - 40, height - 40, stroke_color=(0.15, 0.25, 0.4), line_width=1.2)
        add_rect(24, height - 86, width - 48, 60, fill_color=(0.05, 0.09, 0.18), stroke_color=(0.22, 0.74, 0.97))
        add_text("GLOBAL EXCHANGE S.A.", 34, height - 46, font='F2', size=15, color=(0.22, 0.74, 0.97))
        add_text(
            "REPORTE ANALITICO DE TRANSACCIONES Y RENTABILIDAD CAMBIARIA",
            34,
            height - 62,
            font='F2',
            size=9.5,
            color=(0.95, 0.97, 1.0),
        )
        add_text(f"Generado: {generated_str}", 425, height - 46, font='F1', size=8, color=(0.8, 0.85, 0.92))
        add_text(f"Estado analizado: {filters.get('estado', 'COMPLETADA')}", 425, height - 62, font='F1', size=8, color=(0.8, 0.85, 0.92))

        # Filtros activos
        f_parts = []
        if filters.get('fecha_desde') or filters.get('fecha_hasta'):
            f_parts.append(
                f"Rango: {filters.get('fecha_desde') or '...'} a {filters.get('fecha_hasta') or '...'}"
            )
        else:
            f_parts.append(f"Periodo: {filters.get('period_label', 'Todo el historial')}")
        if filters.get('moneda'):
            f_parts.append(f"Moneda: {filters['moneda']}")
        if filters.get('segmento'):
            f_parts.append(f"Segmento: {filters['segmento']}")
        if filters.get('sucursal'):
            f_parts.append(f"Sucursal: {filters['sucursal']}")
        if filters.get('tipo_operacion'):
            f_parts.append(f"Tipo: {filters['tipo_operacion']}")

        add_rect(24, height - 112, width - 48, 22, fill_color=(0.94, 0.97, 1.0), stroke_color=(0.75, 0.82, 0.9))
        add_text("Filtros: " + " | ".join(f_parts), 32, height - 104, font='F1', size=8, color=(0.15, 0.25, 0.4))

        # Tarjetas KPI (4 columnas)
        y_kpi = height - 178
        box_w = (width - 66) / 4.0
        kpi_cards = [
            ("VOLUMEN OPERADO", cls._fmt_pyg(kpis['total_volume_pyg']), f"{kpis['analyzed_count']} ops."),
            ("GANANCIA SPREAD", cls._fmt_pyg(kpis['total_spread_gain_pyg']), "Margen cambiario"),
            ("COMISIONES SEGMENTO", cls._fmt_pyg(kpis['total_commission_pyg']), "Comisiones cobradas"),
            ("UTILIDAD TOTAL", cls._fmt_pyg(kpis['total_profit_pyg']), f"Margen {cls._fmt_num(kpis['profit_margin_pct'])}%"),
        ]
        for idx, (label, val, sub) in enumerate(kpi_cards):
            bx = 24 + idx * (box_w + 6)
            add_rect(bx, y_kpi, box_w, 58, fill_color=(0.97, 0.98, 1.0), stroke_color=(0.22, 0.55, 0.85))
            add_text(label, bx + 8, y_kpi + 44, font='F2', size=7, color=(0.2, 0.3, 0.45))
            add_text(val[:18], bx + 8, y_kpi + 24, font='F2', size=10, color=(0.05, 0.1, 0.2))
            add_text(sub, bx + 8, y_kpi + 9, font='F1', size=7.5, color=(0.35, 0.4, 0.5))

        cursor_y = y_kpi - 18

        # Seccion 1: Rentabilidad por Segmento
        add_rect(24, cursor_y - 16, width - 48, 18, fill_color=(0.1, 0.18, 0.32))
        add_text("DESGLOSE POR SEGMENTO DE CLIENTE", 32, cursor_y - 10, font='F2', size=8.5, color=(1, 1, 1))
        cursor_y -= 30

        add_text("Segmento", 32, cursor_y, font='F2', size=8)
        add_text("Ops", 130, cursor_y, font='F2', size=8)
        add_text("Part. %", 170, cursor_y, font='F2', size=8)
        add_text("Volumen (PYG)", 225, cursor_y, font='F2', size=8)
        add_text("Spread (PYG)", 335, cursor_y, font='F2', size=8)
        add_text("Comision (PYG)", 430, cursor_y, font='F2', size=8)
        add_text("Utilidad", 515, cursor_y, font='F2', size=8)
        cursor_y -= 14

        for row in report['by_segment'][:6]:
            add_text(row['segment_label'][:16], 32, cursor_y, font='F1', size=8)
            add_text(str(row['tx_count']), 130, cursor_y, font='F1', size=8)
            add_text(f"{cls._fmt_num(row['share_pct'], 1)}%", 170, cursor_y, font='F1', size=8)
            add_text(cls._fmt_pyg(row['volume_pyg']), 225, cursor_y, font='F3', size=7.5)
            add_text(cls._fmt_pyg(row['spread_gain_pyg']), 335, cursor_y, font='F3', size=7.5)
            add_text(cls._fmt_pyg(row['commission_pyg']), 430, cursor_y, font='F3', size=7.5)
            add_text(cls._fmt_pyg(row['total_profit_pyg']), 505, cursor_y, font='F3', size=7.5)
            cursor_y -= 13

        cursor_y -= 10

        # Seccion 2: Rentabilidad por Par de Divisas
        add_rect(24, cursor_y - 16, width - 48, 18, fill_color=(0.1, 0.18, 0.32))
        add_text("DESGLOSE POR PAR DE DIVISAS", 32, cursor_y - 10, font='F2', size=8.5, color=(1, 1, 1))
        cursor_y -= 30

        add_text("Par", 32, cursor_y, font='F2', size=8)
        add_text("Ops (C/V)", 105, cursor_y, font='F2', size=8)
        add_text("Vol. Base", 170, cursor_y, font='F2', size=8)
        add_text("Volumen (PYG)", 260, cursor_y, font='F2', size=8)
        add_text("Spread (PYG)", 370, cursor_y, font='F2', size=8)
        add_text("Utilidad Total", 475, cursor_y, font='F2', size=8)
        cursor_y -= 14

        for row in report['by_currency_pair'][:7]:
            add_text(row['pair'], 32, cursor_y, font='F2', size=8)
            add_text(f"{row['tx_count']} ({row['buy_count']}/{row['sell_count']})", 105, cursor_y, font='F1', size=8)
            add_text(f"{cls._fmt_num(row['native_base_volume'])} {row['base_code']}", 170, cursor_y, font='F3', size=7.5)
            add_text(cls._fmt_pyg(row['volume_pyg']), 260, cursor_y, font='F3', size=7.5)
            add_text(cls._fmt_pyg(row['spread_gain_pyg']), 370, cursor_y, font='F3', size=7.5)
            add_text(cls._fmt_pyg(row['total_profit_pyg']), 475, cursor_y, font='F3', size=7.5)
            cursor_y -= 13

        cursor_y -= 10

        # Seccion 3: Operaciones Recientes (hasta llenar pagina)
        if cursor_y > 140:
            add_rect(24, cursor_y - 16, width - 48, 18, fill_color=(0.1, 0.18, 0.32))
            add_text("DETALLE DE OPERACIONES ANALIZADAS", 32, cursor_y - 10, font='F2', size=8.5, color=(1, 1, 1))
            cursor_y -= 30

            add_text("Referencia", 32, cursor_y, font='F2', size=7.5)
            add_text("Fecha", 130, cursor_y, font='F2', size=7.5)
            add_text("Seg.", 195, cursor_y, font='F2', size=7.5)
            add_text("Par / Tipo", 230, cursor_y, font='F2', size=7.5)
            add_text("Volumen (PYG)", 335, cursor_y, font='F2', size=7.5)
            add_text("Spread", 430, cursor_y, font='F2', size=7.5)
            add_text("Utilidad", 505, cursor_y, font='F2', size=7.5)
            cursor_y -= 13

            for item in report['transactions_rows']:
                if cursor_y < 60:
                    break
                tx = item['transaction']
                add_text(tx.codigo_referencia[:18], 32, cursor_y, font='F3', size=7)
                add_text(item['effective_at_display'], 130, cursor_y, font='F1', size=7)
                add_text(item['segment_code'], 195, cursor_y, font='F1', size=7)
                add_text(f"{item['pair']} {tx.tipo_operacion[:1]}", 230, cursor_y, font='F1', size=7)
                add_text(cls._fmt_pyg(item['volume_pyg']), 335, cursor_y, font='F3', size=7)
                add_text(cls._fmt_pyg(item['spread_gain_pyg']), 430, cursor_y, font='F3', size=7)
                add_text(cls._fmt_pyg(item['total_profit_pyg']), 505, cursor_y, font='F3', size=7)
                cursor_y -= 12

        add_text(
            "GLOBAL EXCHANGE S.A. - Reporte de Inteligencia Financiera (SCRUM-151)",
            145,
            30,
            font='F1',
            size=7.5,
            color=(0.45, 0.5, 0.58),
        )

        content_stream = "\n".join(stream_lines).encode('latin1', errors='replace')
        pdf_objects: List[bytes] = [
            b"<< /Type /Catalog /Pages 2 0 R >>",
            b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            (
                b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595.28 841.89] "
                b"/Resources << /Font << /F1 4 0 R /F2 5 0 R /F3 6 0 R >> >> "
                b"/Contents 7 0 R >>"
            ),
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier /Encoding /WinAnsiEncoding >>",
            f"<< /Length {len(content_stream)} >>\nstream\n".encode('ascii')
            + content_stream
            + b"\nendstream",
        ]

        output = io.BytesIO()
        output.write(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets = []
        for idx, obj in enumerate(pdf_objects, start=1):
            offsets.append(output.tell())
            output.write(f"{idx} 0 obj\n".encode('ascii'))
            output.write(obj)
            output.write(b"\nendobj\n")

        xref_pos = output.tell()
        output.write(f"xref\n0 {len(pdf_objects) + 1}\n".encode('ascii'))
        output.write(b"0000000000 65535 f \n")
        for off in offsets:
            output.write(f"{off:010d} 00000 n \n".encode('ascii'))
        output.write(f"trailer\n<< /Size {len(pdf_objects) + 1} /Root 1 0 R >>\n".encode('ascii'))
        output.write(f"startxref\n{xref_pos}\n%%EOF\n".encode('ascii'))
        return output.getvalue()


class TransactionAnalyticsService:
    """
    Servicio de consultas agregadas y análisis financiero de rentabilidad cambiaria (SCRUM-151).

    Calcula volumen operado, margen de spread obtenido, comisiones por segmento,
    desglose por par de divisas, sucursal/caja y evolución temporal diaria,
    normalizando montos multi-divisa a PYG mediante tasas de cambio vigentes o históricas.
    """

    @classmethod
    def parse_filters(cls, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Normaliza los parámetros GET/JSON de filtrado analítico sin lanzar excepciones ante valores inválidos.
        """
        raw = params or {}
        period = str(raw.get('period') or 'all').strip().lower()
        if period not in PERIOD_DAYS_MAP and period != 'all':
            period = 'all'

        raw_desde = str(raw.get('fecha_desde') or '').strip()
        raw_hasta = str(raw.get('fecha_hasta') or '').strip()
        parsed_desde: Optional[date] = parse_date(raw_desde) if raw_desde else None
        parsed_hasta: Optional[date] = parse_date(raw_hasta) if raw_hasta else None

        if parsed_desde is None and parsed_hasta is None and period in PERIOD_DAYS_MAP:
            today = timezone.localdate()
            parsed_hasta = today
            parsed_desde = today - timedelta(days=PERIOD_DAYS_MAP[period] - 1)
        elif parsed_desde is not None or parsed_hasta is not None:
            period = 'custom'

        moneda = str(raw.get('moneda') or '').strip().upper()
        segmento = str(raw.get('segmento') or '').strip().upper()
        if segmento not in dict(Cliente.Segmentacion.choices):
            segmento = ''

        tipo_operacion = str(raw.get('tipo_operacion') or '').strip().upper()
        if tipo_operacion not in dict(Transaction.TipoOperacion.choices):
            tipo_operacion = ''

        raw_estado = raw.get('estado')
        if raw_estado is None or str(raw_estado).strip() == '':
            estado = Transaction.Estado.COMPLETADA
        else:
            estado_norm = str(raw_estado).strip().upper()
            if estado_norm == 'ALL':
                estado = 'ALL'
            elif estado_norm in dict(Transaction.Estado.choices):
                estado = estado_norm
            else:
                estado = Transaction.Estado.COMPLETADA

        sucursal = str(raw.get('sucursal') or '').strip()
        caja_id_raw = str(raw.get('caja_id') or '').strip()
        caja_id = caja_id_raw if (caja_id_raw == 'ONLINE' or caja_id_raw.isdigit()) else ''

        rate_pair_raw = str(raw.get('rate_pair') or '').strip().upper()
        rate_pair = rate_pair_raw if ('/' in rate_pair_raw and len(rate_pair_raw.split('/')) == 2) else ''

        period_labels = dict(PERIOD_CHOICES)
        period_label = 'Rango personalizado' if period == 'custom' else period_labels.get(period, 'Todo el historial')

        return {
            'period': period,
            'period_label': period_label,
            'fecha_desde': parsed_desde.isoformat() if parsed_desde else '',
            'fecha_hasta': parsed_hasta.isoformat() if parsed_hasta else '',
            'parsed_desde': parsed_desde,
            'parsed_hasta': parsed_hasta,
            'moneda': moneda,
            'segmento': segmento,
            'tipo_operacion': tipo_operacion,
            'estado': estado,
            'sucursal': sucursal,
            'caja_id': caja_id,
            'rate_pair': rate_pair,
        }

    @classmethod
    def _apply_common_filters(cls, qs: QuerySet[Transaction], filters: Dict[str, Any]) -> QuerySet[Transaction]:
        qs = qs.annotate(effective_at=Coalesce('fecha_pago', 'created_at'))

        if filters.get('parsed_desde'):
            qs = qs.filter(effective_at__date__gte=filters['parsed_desde'])
        if filters.get('parsed_hasta'):
            qs = qs.filter(effective_at__date__lte=filters['parsed_hasta'])
        if filters.get('moneda'):
            code = filters['moneda']
            qs = qs.filter(Q(base_currency__code__iexact=code) | Q(target_currency__code__iexact=code))
        if filters.get('segmento'):
            qs = qs.filter(cliente__segmentacion=filters['segmento'])
        if filters.get('tipo_operacion'):
            qs = qs.filter(tipo_operacion=filters['tipo_operacion'])

        sucursal = filters.get('sucursal')
        caja_id = filters.get('caja_id')
        if sucursal == 'ONLINE' or caja_id == 'ONLINE':
            qs = qs.filter(cash_movements__isnull=True)
        else:
            if sucursal:
                qs = qs.filter(cash_movements__shift__cash_register__branch_name=sucursal)
            if caja_id:
                qs = qs.filter(cash_movements__shift__cash_register_id=int(caja_id))

        return qs.distinct()

    @classmethod
    def build_filtered_queryset(cls, filters: Dict[str, Any]) -> QuerySet[Transaction]:
        """
        Retorna el queryset optimizado de transacciones aplicando filtros temporales,
        de divisa, segmento, tipo, estado y sucursal/caja.
        """
        qs = (
            Transaction.objects.select_related(
                'cliente',
                'base_currency',
                'target_currency',
                'exchange_rate',
                'exchange_rate__base_currency',
                'exchange_rate__target_currency',
                'usuario',
            )
            .prefetch_related('cash_movements__shift__cash_register')
        )
        qs = cls._apply_common_filters(qs, filters)
        estado = filters.get('estado', Transaction.Estado.COMPLETADA)
        if estado and estado != 'ALL':
            qs = qs.filter(estado=estado)
        return qs.order_by('-effective_at', '-id')

    @classmethod
    def _build_rate_to_pyg_map(cls) -> Dict[str, Decimal]:
        """
        Construye un mapa ``{CODIGO_MONEDA: factor_mid_a_PYG}`` usando la cotización
        más reciente por par para normalizar métricas multi-divisa a Guaraníes.
        """
        rate_map: Dict[str, Decimal] = {'PYG': Decimal('1.000000')}

        rates_to_pyg = (
            ExchangeRate.objects.filter(target_currency__code='PYG')
            .select_related('base_currency')
            .order_by('-is_active', '-valid_from', '-created_at')
        )
        for rate in rates_to_pyg:
            code = rate.base_currency.code.upper()
            if code not in rate_map:
                rate_map[code] = ((rate.buy_rate + rate.sell_rate) / Decimal('2.00')).quantize(
                    DECIMAL_RATE, rounding=ROUND_HALF_UP
                )

        # Inversa PYG -> X si existe
        rates_from_pyg = (
            ExchangeRate.objects.filter(base_currency__code='PYG')
            .select_related('target_currency')
            .order_by('-is_active', '-valid_from', '-created_at')
        )
        for rate in rates_from_pyg:
            code = rate.target_currency.code.upper()
            mid = (rate.buy_rate + rate.sell_rate) / Decimal('2.00')
            if code not in rate_map and mid > Decimal('0'):
                rate_map[code] = (Decimal('1.00') / mid).quantize(DECIMAL_RATE, rounding=ROUND_HALF_UP)

        return rate_map

    @classmethod
    def _build_latest_pair_rates(cls) -> Dict[Tuple[int, int], ExchangeRate]:
        pair_map: Dict[Tuple[int, int], ExchangeRate] = {}
        for rate in ExchangeRate.objects.select_related('base_currency', 'target_currency').order_by(
            '-is_active', '-valid_from', '-created_at'
        ):
            key = (rate.base_currency_id, rate.target_currency_id)
            if key not in pair_map:
                pair_map[key] = rate
        return pair_map

    @classmethod
    def _build_segment_discount_map(cls) -> Dict[str, Decimal]:
        discounts: Dict[str, Decimal] = {}
        for rule in SegmentCommission.objects.filter(is_active=True):
            discounts[rule.segment] = rule.spread_discount_percentage or DECIMAL_ZERO
        return discounts

    @classmethod
    def _resolve_pyg_factor(
        cls,
        currency_code: str,
        tx_rate: Optional[ExchangeRate],
        rate_to_pyg_map: Dict[str, Decimal],
    ) -> Decimal:
        code = (currency_code or 'PYG').upper()
        if code == 'PYG':
            return Decimal('1.000000')

        if tx_rate:
            base_c = tx_rate.base_currency.code.upper()
            target_c = tx_rate.target_currency.code.upper()
            mid = (tx_rate.buy_rate + tx_rate.sell_rate) / Decimal('2.00')
            if base_c == code and target_c == 'PYG' and mid > Decimal('0'):
                return mid.quantize(DECIMAL_RATE, rounding=ROUND_HALF_UP)
            if base_c == 'PYG' and target_c == code and mid > Decimal('0'):
                return (Decimal('1.00') / mid).quantize(DECIMAL_RATE, rounding=ROUND_HALF_UP)

        return rate_to_pyg_map.get(code, DECIMAL_ZERO)

    @classmethod
    def compute_transaction_metrics(
        cls,
        tx: Transaction,
        rate_to_pyg_map: Dict[str, Decimal],
        latest_pair_rates: Dict[Tuple[int, int], ExchangeRate],
        segment_discount_map: Dict[str, Decimal],
    ) -> Dict[str, Any]:
        """
        Calcula métricas individuales de volumen, ganancia por spread, comisión y origen físico/canal.
        """
        segment_code = getattr(tx.cliente, 'segmentacion', Cliente.Segmentacion.MINORISTA)
        segment_label = dict(Cliente.Segmentacion.choices).get(segment_code, segment_code)

        if tx.tipo_operacion == Transaction.TipoOperacion.COMPRA:
            base_amount = tx.monto_destino
            target_amount = tx.monto_origen
        else:
            base_amount = tx.monto_origen
            target_amount = tx.monto_destino

        base_code = tx.base_currency.code.upper()
        target_code = tx.target_currency.code.upper()

        rate_obj = tx.exchange_rate or latest_pair_rates.get((tx.base_currency_id, tx.target_currency_id))

        # Factor de conversión a PYG para target_currency y moneda_origen
        target_to_pyg = cls._resolve_pyg_factor(target_code, rate_obj, rate_to_pyg_map)
        base_to_pyg = cls._resolve_pyg_factor(base_code, rate_obj, rate_to_pyg_map)

        # Volumen normalizado a PYG
        if target_code == 'PYG':
            volume_pyg = target_amount
        elif base_code == 'PYG':
            volume_pyg = base_amount
        elif base_to_pyg > Decimal('0'):
            volume_pyg = (base_amount * base_to_pyg).quantize(DECIMAL_TWO, rounding=ROUND_HALF_UP)
        elif target_to_pyg > Decimal('0'):
            volume_pyg = (target_amount * target_to_pyg).quantize(DECIMAL_TWO, rounding=ROUND_HALF_UP)
        else:
            volume_pyg = tx.monto_origen

        # Ganancia por spread: mitad del spread efectivo respecto al punto medio (mid_rate)
        spread_gain_native = DECIMAL_ZERO
        if rate_obj and rate_obj.base_currency_id == tx.base_currency_id and rate_obj.target_currency_id == tx.target_currency_id:
            raw_spread = max(DECIMAL_ZERO, rate_obj.sell_rate - rate_obj.buy_rate)
            discount_pct = segment_discount_map.get(segment_code, DECIMAL_ZERO)
            effective_spread = raw_spread * max(DECIMAL_ZERO, (Decimal('100.00') - discount_pct) / Decimal('100.00'))
            unit_margin = effective_spread / Decimal('2.00')
            spread_gain_native = (base_amount * unit_margin).quantize(DECIMAL_TWO, rounding=ROUND_HALF_UP)

        if target_code == 'PYG':
            spread_gain_pyg = spread_gain_native.quantize(DECIMAL_TWO, rounding=ROUND_HALF_UP)
            commission_pyg = (tx.comision_segmento or DECIMAL_ZERO).quantize(DECIMAL_TWO, rounding=ROUND_HALF_UP)
        elif target_to_pyg > Decimal('0'):
            spread_gain_pyg = (spread_gain_native * target_to_pyg).quantize(DECIMAL_TWO, rounding=ROUND_HALF_UP)
            commission_pyg = ((tx.comision_segmento or DECIMAL_ZERO) * target_to_pyg).quantize(
                DECIMAL_TWO, rounding=ROUND_HALF_UP
            )
        else:
            spread_gain_pyg = spread_gain_native.quantize(DECIMAL_TWO, rounding=ROUND_HALF_UP)
            commission_pyg = (tx.comision_segmento or DECIMAL_ZERO).quantize(DECIMAL_TWO, rounding=ROUND_HALF_UP)

        total_profit_pyg = (spread_gain_pyg + commission_pyg).quantize(DECIMAL_TWO, rounding=ROUND_HALF_UP)
        profit_margin_pct = (
            ((total_profit_pyg / volume_pyg) * Decimal('100.00')).quantize(DECIMAL_TWO, rounding=ROUND_HALF_UP)
            if volume_pyg > Decimal('0')
            else DECIMAL_ZERO
        )

        # Origen físico (Caja / Sucursal) o Canal Online
        movements = list(tx.cash_movements.all())
        if movements:
            reg = movements[0].shift.cash_register
            branch_key = reg.branch_name
            branch_label = reg.branch_name
            register_code = reg.register_code
            register_name = reg.name
            channel_label = f"{reg.branch_name} ({reg.register_code})"
        else:
            branch_key = 'ONLINE'
            branch_label = 'Canal Online / Digital'
            register_code = tx.pasarela_pago or 'ONLINE'
            register_name = tx.pasarela_pago or 'Pasarela Web'
            channel_label = f"Canal Online ({register_code})"

        effective_dt = getattr(tx, 'effective_at', None) or tx.fecha_pago or tx.created_at
        local_dt = timezone.localtime(effective_dt) if timezone.is_aware(effective_dt) else effective_dt

        return {
            'transaction': tx,
            'pair': f"{base_code}/{target_code}",
            'base_code': base_code,
            'target_code': target_code,
            'segment_code': segment_code,
            'segment_label': segment_label,
            'base_amount': base_amount,
            'target_amount': target_amount,
            'volume_pyg': volume_pyg.quantize(DECIMAL_TWO, rounding=ROUND_HALF_UP),
            'spread_gain_native': spread_gain_native,
            'spread_gain_pyg': spread_gain_pyg,
            'commission_native': (tx.comision_segmento or DECIMAL_ZERO).quantize(DECIMAL_TWO, rounding=ROUND_HALF_UP),
            'commission_pyg': commission_pyg,
            'total_profit_pyg': total_profit_pyg,
            'profit_margin_pct': profit_margin_pct,
            'branch_key': branch_key,
            'branch_label': branch_label,
            'register_code': register_code,
            'register_name': register_name,
            'channel_label': channel_label,
            'effective_date': local_dt.date(),
            'effective_at_display': local_dt.strftime('%d/%m/%Y %H:%M'),
        }

    @classmethod
    def get_analytics_report(cls, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Ejecuta las consultas agregadas y consolida el reporte completo de rentabilidad,
        volumen operado, comisiones por segmento, pares, sucursales y serie temporal.
        """
        filters = cls.parse_filters(params)

        # Conteo de estados sobre los filtros comunes (sin filtrar por estado)
        base_status_qs = cls._apply_common_filters(Transaction.objects.all(), filters)
        total_matching_all_states = base_status_qs.count()
        completed_count = base_status_qs.filter(estado=Transaction.Estado.COMPLETADA).count()
        pending_count = base_status_qs.filter(estado=Transaction.Estado.PENDIENTE).count()
        cancelled_count = base_status_qs.filter(estado=Transaction.Estado.CANCELADA).count()

        tx_queryset = cls.build_filtered_queryset(filters)
        transactions_list = list(tx_queryset)

        rate_to_pyg_map = cls._build_rate_to_pyg_map()
        latest_pair_rates = cls._build_latest_pair_rates()
        segment_discount_map = cls._build_segment_discount_map()

        rows = [
            cls.compute_transaction_metrics(tx, rate_to_pyg_map, latest_pair_rates, segment_discount_map)
            for tx in transactions_list
        ]

        total_volume_pyg = DECIMAL_ZERO
        total_spread_gain_pyg = DECIMAL_ZERO
        total_commission_pyg = DECIMAL_ZERO
        total_profit_pyg = DECIMAL_ZERO
        buy_count = 0
        sell_count = 0

        segment_buckets: Dict[str, Dict[str, Any]] = {}
        segment_labels = dict(Cliente.Segmentacion.choices)
        for seg_code, seg_name in Cliente.Segmentacion.choices:
            segment_buckets[seg_code] = {
                'segment_code': seg_code,
                'segment_label': seg_name,
                'tx_count': 0,
                'volume_pyg': DECIMAL_ZERO,
                'spread_gain_pyg': DECIMAL_ZERO,
                'commission_pyg': DECIMAL_ZERO,
                'total_profit_pyg': DECIMAL_ZERO,
                'avg_ticket_pyg': DECIMAL_ZERO,
                'share_pct': DECIMAL_ZERO,
            }

        pair_buckets: Dict[str, Dict[str, Any]] = {}
        branch_buckets: Dict[Tuple[str, str], Dict[str, Any]] = {}
        daily_buckets: Dict[date, Dict[str, Any]] = defaultdict(
            lambda: {
                'tx_count': 0,
                'volume_pyg': DECIMAL_ZERO,
                'spread_gain_pyg': DECIMAL_ZERO,
                'commission_pyg': DECIMAL_ZERO,
                'total_profit_pyg': DECIMAL_ZERO,
            }
        )

        for item in rows:
            tx = item['transaction']
            vol = item['volume_pyg']
            spr = item['spread_gain_pyg']
            com = item['commission_pyg']
            prof = item['total_profit_pyg']

            total_volume_pyg += vol
            total_spread_gain_pyg += spr
            total_commission_pyg += com
            total_profit_pyg += prof

            if tx.tipo_operacion == Transaction.TipoOperacion.COMPRA:
                buy_count += 1
            else:
                sell_count += 1

            # Por segmento
            seg = item['segment_code']
            if seg not in segment_buckets:
                segment_buckets[seg] = {
                    'segment_code': seg,
                    'segment_label': segment_labels.get(seg, seg),
                    'tx_count': 0,
                    'volume_pyg': DECIMAL_ZERO,
                    'spread_gain_pyg': DECIMAL_ZERO,
                    'commission_pyg': DECIMAL_ZERO,
                    'total_profit_pyg': DECIMAL_ZERO,
                    'avg_ticket_pyg': DECIMAL_ZERO,
                    'share_pct': DECIMAL_ZERO,
                }
            sb = segment_buckets[seg]
            sb['tx_count'] += 1
            sb['volume_pyg'] += vol
            sb['spread_gain_pyg'] += spr
            sb['commission_pyg'] += com
            sb['total_profit_pyg'] += prof

            # Por par de divisas
            pair = item['pair']
            if pair not in pair_buckets:
                pair_buckets[pair] = {
                    'pair': pair,
                    'base_code': item['base_code'],
                    'target_code': item['target_code'],
                    'base_currency': tx.base_currency,
                    'target_currency': tx.target_currency,
                    'tx_count': 0,
                    'buy_count': 0,
                    'sell_count': 0,
                    'native_base_volume': DECIMAL_ZERO,
                    'native_target_volume': DECIMAL_ZERO,
                    'volume_pyg': DECIMAL_ZERO,
                    'spread_gain_pyg': DECIMAL_ZERO,
                    'commission_pyg': DECIMAL_ZERO,
                    'total_profit_pyg': DECIMAL_ZERO,
                }
            pb = pair_buckets[pair]
            pb['tx_count'] += 1
            if tx.tipo_operacion == Transaction.TipoOperacion.COMPRA:
                pb['buy_count'] += 1
            else:
                pb['sell_count'] += 1
            pb['native_base_volume'] += item['base_amount']
            pb['native_target_volume'] += item['target_amount']
            pb['volume_pyg'] += vol
            pb['spread_gain_pyg'] += spr
            pb['commission_pyg'] += com
            pb['total_profit_pyg'] += prof

            # Por sucursal / caja / canal
            b_key = (item['branch_label'], item['register_code'])
            if b_key not in branch_buckets:
                branch_buckets[b_key] = {
                    'branch_label': item['branch_label'],
                    'register_code': item['register_code'],
                    'register_name': item['register_name'],
                    'tx_count': 0,
                    'volume_pyg': DECIMAL_ZERO,
                    'spread_gain_pyg': DECIMAL_ZERO,
                    'commission_pyg': DECIMAL_ZERO,
                    'total_profit_pyg': DECIMAL_ZERO,
                }
            bb = branch_buckets[b_key]
            bb['tx_count'] += 1
            bb['volume_pyg'] += vol
            bb['spread_gain_pyg'] += spr
            bb['commission_pyg'] += com
            bb['total_profit_pyg'] += prof

            # Serie temporal diaria
            db = daily_buckets[item['effective_date']]
            db['tx_count'] += 1
            db['volume_pyg'] += vol
            db['spread_gain_pyg'] += spr
            db['commission_pyg'] += com
            db['total_profit_pyg'] += prof

        analyzed_count = len(rows)
        avg_ticket_pyg = (
            (total_volume_pyg / Decimal(analyzed_count)).quantize(DECIMAL_TWO, rounding=ROUND_HALF_UP)
            if analyzed_count > 0
            else DECIMAL_ZERO
        )
        profit_margin_pct = (
            ((total_profit_pyg / total_volume_pyg) * Decimal('100.00')).quantize(DECIMAL_TWO, rounding=ROUND_HALF_UP)
            if total_volume_pyg > DECIMAL_ZERO
            else DECIMAL_ZERO
        )

        # Finalizar promedios y porcentajes por segmento
        by_segment: List[Dict[str, Any]] = []
        for seg_code, _ in Cliente.Segmentacion.choices:
            sb = segment_buckets[seg_code]
            if sb['tx_count'] > 0:
                sb['avg_ticket_pyg'] = (sb['volume_pyg'] / Decimal(sb['tx_count'])).quantize(
                    DECIMAL_TWO, rounding=ROUND_HALF_UP
                )
            if total_volume_pyg > DECIMAL_ZERO:
                sb['share_pct'] = ((sb['volume_pyg'] / total_volume_pyg) * Decimal('100.00')).quantize(
                    DECIMAL_TWO, rounding=ROUND_HALF_UP
                )
            by_segment.append(sb)

        by_currency_pair = sorted(
            pair_buckets.values(),
            key=lambda x: (x['volume_pyg'], x['tx_count']),
            reverse=True,
        )
        by_branch = sorted(
            branch_buckets.values(),
            key=lambda x: (x['volume_pyg'], x['tx_count']),
            reverse=True,
        )

        daily_series = [
            {
                'date': d.isoformat(),
                'label': d.strftime('%d/%m/%Y'),
                'tx_count': vals['tx_count'],
                'volume_pyg': vals['volume_pyg'].quantize(DECIMAL_TWO, rounding=ROUND_HALF_UP),
                'spread_gain_pyg': vals['spread_gain_pyg'].quantize(DECIMAL_TWO, rounding=ROUND_HALF_UP),
                'commission_pyg': vals['commission_pyg'].quantize(DECIMAL_TWO, rounding=ROUND_HALF_UP),
                'total_profit_pyg': vals['total_profit_pyg'].quantize(DECIMAL_TWO, rounding=ROUND_HALF_UP),
            }
            for d, vals in sorted(daily_buckets.items(), key=lambda kv: kv[0])
        ]

        # Opciones para selectores de filtro
        currencies = list(Currency.objects.filter(is_active=True).order_by('code'))
        pyg_currency = next((c for c in currencies if c.code == 'PYG'), None) or {
            'code': 'PYG',
            'symbol': '₲',
            'decimals': 0,
        }
        branches = list(
            CashRegister.objects.filter(is_active=True)
            .values_list('branch_name', flat=True)
            .distinct()
            .order_by('branch_name')
        )
        registers = list(CashRegister.objects.filter(is_active=True).order_by('branch_name', 'register_code'))

        # Evolución histórica de tasas para el filtro seleccionado (alimenta SCRUM-152)
        pair_tuples = list(
            ExchangeRate.objects.values_list('base_currency__code', 'target_currency__code')
            .distinct()
            .order_by('base_currency__code', 'target_currency__code')
        )
        available_rate_pairs = [f"{b}/{t}" for b, t in pair_tuples]

        selected_rate_pair = filters.get('rate_pair') or ''
        if not selected_rate_pair:
            if filters.get('moneda'):
                m_code = filters['moneda']
                if f"{m_code}/PYG" in available_rate_pairs:
                    selected_rate_pair = f"{m_code}/PYG"
                else:
                    matching = [p for p in available_rate_pairs if m_code in p.split('/')]
                    selected_rate_pair = matching[0] if matching else ''
            elif 'USD/PYG' in available_rate_pairs:
                selected_rate_pair = 'USD/PYG'
            elif available_rate_pairs:
                selected_rate_pair = available_rate_pairs[0]

        filters['rate_pair'] = selected_rate_pair

        rate_qs = ExchangeRate.objects.select_related('base_currency', 'target_currency').order_by('valid_from')
        if selected_rate_pair and '/' in selected_rate_pair:
            b_code, t_code = selected_rate_pair.split('/', 1)
            rate_qs = rate_qs.filter(base_currency__code__iexact=b_code, target_currency__code__iexact=t_code)
        elif filters.get('moneda'):
            code = filters['moneda']
            rate_qs = rate_qs.filter(Q(base_currency__code__iexact=code) | Q(target_currency__code__iexact=code))
        else:
            rate_qs = rate_qs.filter(base_currency__code='USD', target_currency__code='PYG')
        if filters.get('parsed_desde'):
            rate_qs = rate_qs.filter(valid_from__date__gte=filters['parsed_desde'])
        if filters.get('parsed_hasta'):
            rate_qs = rate_qs.filter(valid_from__date__lte=filters['parsed_hasta'])

        rate_evolution = [
            {
                'pair': f"{r.base_currency.code}/{r.target_currency.code}",
                'date': timezone.localtime(r.valid_from).strftime('%d/%m/%Y')
                if timezone.is_aware(r.valid_from)
                else r.valid_from.strftime('%d/%m/%Y'),
                'buy_rate': float(r.buy_rate),
                'sell_rate': float(r.sell_rate),
                'spread': float(r.spread),
            }
            for r in rate_qs[:90]
        ]

        return {
            'filters': filters,
            'filter_options': {
                'period_options': PERIOD_CHOICES,
                'currencies': currencies,
                'segments': Cliente.Segmentacion.choices,
                'operation_types': Transaction.TipoOperacion.choices,
                'branches': branches,
                'registers': registers,
                'available_rate_pairs': available_rate_pairs,
                'statuses': (
                    ('COMPLETADA', 'Completadas / Liquidadas'),
                    ('ALL', 'Todos los estados'),
                    ('PENDIENTE', 'Pendientes'),
                    ('CANCELADA', 'Canceladas'),
                ),
            },
            'pyg_currency': pyg_currency,
            'kpis': {
                'total_matching_all_states': total_matching_all_states,
                'completed_count': completed_count,
                'pending_count': pending_count,
                'cancelled_count': cancelled_count,
                'analyzed_count': analyzed_count,
                'buy_count': buy_count,
                'sell_count': sell_count,
                'total_volume_pyg': total_volume_pyg.quantize(DECIMAL_TWO, rounding=ROUND_HALF_UP),
                'total_spread_gain_pyg': total_spread_gain_pyg.quantize(DECIMAL_TWO, rounding=ROUND_HALF_UP),
                'total_commission_pyg': total_commission_pyg.quantize(DECIMAL_TWO, rounding=ROUND_HALF_UP),
                'total_profit_pyg': total_profit_pyg.quantize(DECIMAL_TWO, rounding=ROUND_HALF_UP),
                'avg_ticket_pyg': avg_ticket_pyg,
                'profit_margin_pct': profit_margin_pct,
            },
            'by_segment': by_segment,
            'by_currency_pair': by_currency_pair,
            'by_branch': by_branch,
            'daily_series': daily_series,
            'rate_evolution': rate_evolution,
            'transactions_rows': rows,
        }

    @classmethod
    def serialize_report_json(cls, report: Dict[str, Any]) -> Dict[str, Any]:
        """
        Convierte el reporte analítico en un diccionario 100% serializable a JSON para APIs y Chart.js.
        """
        kpis = report['kpis']
        filters = report['filters']
        return {
            'success': True,
            'filters': {
                'period': filters['period'],
                'period_label': filters['period_label'],
                'fecha_desde': filters['fecha_desde'],
                'fecha_hasta': filters['fecha_hasta'],
                'moneda': filters['moneda'],
                'segmento': filters['segmento'],
                'tipo_operacion': filters['tipo_operacion'],
                'estado': filters['estado'],
                'sucursal': filters['sucursal'],
                'caja_id': filters['caja_id'],
                'rate_pair': filters.get('rate_pair', ''),
            },
            'available_rate_pairs': report.get('filter_options', {}).get('available_rate_pairs', []),
            'kpis': {
                'total_matching_all_states': kpis['total_matching_all_states'],
                'completed_count': kpis['completed_count'],
                'pending_count': kpis['pending_count'],
                'cancelled_count': kpis['cancelled_count'],
                'analyzed_count': kpis['analyzed_count'],
                'buy_count': kpis['buy_count'],
                'sell_count': kpis['sell_count'],
                'total_volume_pyg': float(kpis['total_volume_pyg']),
                'total_spread_gain_pyg': float(kpis['total_spread_gain_pyg']),
                'total_commission_pyg': float(kpis['total_commission_pyg']),
                'total_profit_pyg': float(kpis['total_profit_pyg']),
                'avg_ticket_pyg': float(kpis['avg_ticket_pyg']),
                'profit_margin_pct': float(kpis['profit_margin_pct']),
            },
            'by_segment': [
                {
                    'segment_code': row['segment_code'],
                    'segment_label': row['segment_label'],
                    'tx_count': row['tx_count'],
                    'volume_pyg': float(row['volume_pyg']),
                    'spread_gain_pyg': float(row['spread_gain_pyg']),
                    'commission_pyg': float(row['commission_pyg']),
                    'total_profit_pyg': float(row['total_profit_pyg']),
                    'avg_ticket_pyg': float(row['avg_ticket_pyg']),
                    'share_pct': float(row['share_pct']),
                }
                for row in report['by_segment']
            ],
            'by_currency_pair': [
                {
                    'pair': row['pair'],
                    'base_code': row['base_code'],
                    'target_code': row['target_code'],
                    'tx_count': row['tx_count'],
                    'buy_count': row['buy_count'],
                    'sell_count': row['sell_count'],
                    'native_base_volume': float(row['native_base_volume']),
                    'native_target_volume': float(row['native_target_volume']),
                    'volume_pyg': float(row['volume_pyg']),
                    'spread_gain_pyg': float(row['spread_gain_pyg']),
                    'commission_pyg': float(row['commission_pyg']),
                    'total_profit_pyg': float(row['total_profit_pyg']),
                }
                for row in report['by_currency_pair']
            ],
            'by_branch': [
                {
                    'branch_label': row['branch_label'],
                    'register_code': row['register_code'],
                    'register_name': row['register_name'],
                    'tx_count': row['tx_count'],
                    'volume_pyg': float(row['volume_pyg']),
                    'spread_gain_pyg': float(row['spread_gain_pyg']),
                    'commission_pyg': float(row['commission_pyg']),
                    'total_profit_pyg': float(row['total_profit_pyg']),
                }
                for row in report['by_branch']
            ],
            'daily_series': [
                {
                    'date': row['date'],
                    'label': row['label'],
                    'tx_count': row['tx_count'],
                    'volume_pyg': float(row['volume_pyg']),
                    'spread_gain_pyg': float(row['spread_gain_pyg']),
                    'commission_pyg': float(row['commission_pyg']),
                    'total_profit_pyg': float(row['total_profit_pyg']),
                }
                for row in report['daily_series']
            ],
            'rate_evolution': report['rate_evolution'],
        }

    @classmethod
    def export_csv(cls, report: Dict[str, Any]) -> str:
        """
        Genera el contenido CSV (UTF-8 con BOM) del reporte analítico y detalle de operaciones.
        """
        output = io.StringIO()
        output.write('\ufeff')
        writer = csv.writer(output, delimiter=';')

        kpis = report['kpis']
        filters = report['filters']

        writer.writerow(['GLOBAL EXCHANGE S.A. — REPORTE ANALITICO DE RENTABILIDAD CAMBIARIA'])
        writer.writerow(['Estado analizado', filters['estado'], 'Periodo', filters['period_label']])
        writer.writerow([
            'Volumen Operado (PYG)',
            f"{kpis['total_volume_pyg']:.2f}",
            'Ganancia Spread (PYG)',
            f"{kpis['total_spread_gain_pyg']:.2f}",
            'Comisiones Segmento (PYG)',
            f"{kpis['total_commission_pyg']:.2f}",
            'Utilidad Total (PYG)',
            f"{kpis['total_profit_pyg']:.2f}",
        ])
        writer.writerow([])

        writer.writerow(['RESUMEN POR SEGMENTO DE CLIENTE'])
        writer.writerow(['Segmento', 'Codigo', 'Operaciones', 'Participacion %', 'Volumen PYG', 'Spread PYG', 'Comisiones PYG', 'Utilidad Total PYG'])
        for row in report['by_segment']:
            writer.writerow([
                row['segment_label'],
                row['segment_code'],
                row['tx_count'],
                f"{row['share_pct']:.2f}",
                f"{row['volume_pyg']:.2f}",
                f"{row['spread_gain_pyg']:.2f}",
                f"{row['commission_pyg']:.2f}",
                f"{row['total_profit_pyg']:.2f}",
            ])
        writer.writerow([])

        writer.writerow(['DETALLE DE TRANSACCIONES ANALIZADAS'])
        writer.writerow([
            'Referencia',
            'Fecha Operacion',
            'Cliente',
            'Segmento',
            'Tipo',
            'Par',
            'Sucursal / Canal',
            'Caja / Pasarela',
            'Estado',
            'Monto Base',
            'Volumen PYG',
            'Ganancia Spread PYG',
            'Comision PYG',
            'Utilidad Total PYG',
        ])
        for item in report['transactions_rows']:
            tx = item['transaction']
            writer.writerow([
                tx.codigo_referencia,
                item['effective_at_display'],
                tx.cliente.nombre,
                item['segment_label'],
                tx.tipo_operacion,
                item['pair'],
                item['branch_label'],
                item['register_code'],
                tx.estado,
                f"{item['base_amount']:.2f}",
                f"{item['volume_pyg']:.2f}",
                f"{item['spread_gain_pyg']:.2f}",
                f"{item['commission_pyg']:.2f}",
                f"{item['total_profit_pyg']:.2f}",
            ])

        return output.getvalue()

    @classmethod
    def export_pdf(cls, report: Dict[str, Any]) -> bytes:
        """Genera la versión binaria PDF del reporte analítico de rentabilidad."""
        return TransactionReportPdfGenerator.generate_pdf(report)
