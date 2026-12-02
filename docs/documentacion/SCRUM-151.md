# SCRUM-151: Módulo de reportes analíticos de transacciones y rentabilidad cambiaria

**Ticket Jira:** `SCRUM-151` (Sprint 6 — Hito 8)  
**Responsable:** Mauricio González  
**Estado:** Finalizado

---

## 🎯 Objetivo

Desarrollar en `transactions/` el motor de consultas agregadas y reportes analíticos para calcular el **volumen operado**, **margen de spread obtenido** y **comisiones por segmento de cliente**, con filtros temporales, de divisa, tipo de operación, estado y sucursal/caja, además de exportación a **CSV** y **PDF** y API JSON preparatoria para el tablero interactivo (`SCRUM-152`).

---

## 🛠️ Solución implementada

1. **Servicio analítico `TransactionAnalyticsService` (`transactions/analytics.py`, re-exportado en `transactions/services.py`):**
   - `parse_filters()`: normalización segura de filtros rápidos (`all`, `7d`, `30d`, `90d`, `1y`), rango personalizado (`fecha_desde`, `fecha_hasta`), `moneda`, `segmento`, `tipo_operacion`, `estado` (`COMPLETADA` por defecto para KPIs financieros), `sucursal` (incluyendo `ONLINE`) y `caja_id`.
   - Normalización multi-divisa a PYG mediante tasa media vigente/histórica (`_build_rate_to_pyg_map`, `_resolve_pyg_factor`), evitando sumar importes heterogéneos sin conversión.
   - Cálculo de ganancia bruta por spread por operación descontando la bonificación preferencial del segmento (`SegmentCommission.spread_discount_percentage`) respecto al punto medio (`(sell_rate - buy_rate) / 2 * (1 - discount / 100)`), más `comision_segmento` normalizada a PYG.
   - Agregaciones por **Segmento** (`MIN`, `MAY`, `COR`, `VIP`), **Par de Divisas**, **Sucursal / Caja / Canal Online**, **Serie Temporal Diaria** (`daily_series`) y evolución histórica de tasas (`rate_evolution`).

2. **Exportación CSV y PDF (`transactions/analytics.py`):**
   - `export_csv()`: archivo CSV UTF-8 con BOM separado por `;`, incluyendo resumen de KPIs, resumen por segmento y detalle completo por transacción.
   - `TransactionReportPdfGenerator` (`export_pdf()`): generador nativo PDF-1.4 con tarjetas de KPIs, tablas por segmento/par y detalle de operaciones filtradas.

3. **Vistas, API JSON, URLs e Interfaz Web (`transactions/views.py`, `transactions/urls.py`, `templates/transactions/analytics_report.html`, `templates/base.html`, `templates/transactions/transaction_list.html`):**
   - `/transactions/reports/` (`TransactionAnalyticsReportView`): reporte interactivo protegido por RBAC (`admin`, `operator`).
   - `/transactions/reports/export/csv/` (`TransactionAnalyticsExportCsvView`) y `/transactions/reports/export/pdf/` (`TransactionAnalyticsExportPdfView`).
   - `/transactions/api/analytics/` (`TransactionAnalyticsApiView`): endpoint JSON autenticado con verificación RBAC (`401`/`403`/`200`).
   - Acceso directo integrado en el sidebar (`📊 Reportes Analíticos`) y en `transaction_list.html`.

---

## ✅ Verificación

- Pruebas específicas: `transactions/tests/test_scrum_151_analytics.py` (**4/4 OK**).
- Suite global completa: **770/770 tests OK** (`0` fallos, `0` errores).
- Documentación Sphinx compilada con `transactions.analytics` sin errores (`build succeeded`).
