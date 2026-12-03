# SCRUM-152: Tablero interactivo de control de ganancias y evolución de tasas

**Ticket Jira:** `SCRUM-152` (Sprint 6 — Hito 8)  
**Responsable:** Mauricio González  
**Estado:** Finalizado

---

## 🎯 Objetivo

Diseñar e integrar el tablero gerencial interactivo (`templates/transactions/dashboard_profits.html`) con gráficos **Chart.js** responsivos que representen tendencias de volumen operado, márgenes por spread, comisiones, utilidades netas por segmento y sucursal/canal, además de la evolución histórica de cotizaciones.

---

## 🛠️ Solución implementada

1. **Soporte Backend para Selector de Par de Tasas (`transactions/analytics.py`, `transactions/views.py`, `transactions/urls.py`):**
   - Añadido el filtro `rate_pair` en `TransactionAnalyticsService.parse_filters()`, `get_analytics_report()` y `serialize_report_json()`, junto con `available_rate_pairs` para alternar dinámicamente la serie histórica de compra, venta y spread (`ExchangeRate`).
   - Creada la vista `ProfitDashboardView` (`RoleRequiredMixin`, roles `admin`, `operator`) en `/transactions/dashboard/profits/` (`transactions:dashboard_profits`), inyectando los datos iniciales de forma segura con `json_script`.

2. **Tablero Gráfico Interactivo (`templates/transactions/dashboard_profits.html`):**
   - Tarjetas KPI responsivas (Volumen Transaccionado, Ganancia Bruta por Spread, Comisiones Netas, Utilidad Total Neta + `%` de margen).
   - Cinco gráficos **Chart.js v4.4.7** responsivos con estados vacíos y actualización AJAX en tiempo real contra `/transactions/api/analytics/`:
     1. **Tendencia de Utilidades Netas:** barras apiladas (`Spread + Comisiones`) + línea superpuesta de `Utilidad Neta Total`.
     2. **Tendencia de Volumen Operado:** área diaria de volumen en PYG con eje secundario de cantidad de operaciones.
     3. **Evolución Histórica de Cotizaciones y Spread:** tasas de compra, venta y spread cambiario con selector de par `rate_pair`.
     4. **Distribución de Utilidad por Segmento:** gráfico tipo dona (`MIN`, `MAY`, `COR`, `VIP`).
     5. **Rentabilidad por Sucursal / Caja / Canal:** gráfico de barras horizontales apiladas.
   - Sincronización automática de los enlaces de exportación `CSV`, `PDF` y acceso al `Reporte Detallado` con los filtros activos.

3. **Navegación (`templates/base.html`, `templates/transactions/analytics_report.html`):**
   - Incorporado `📈 Tablero de Ganancias` en la sección *Reportes y soporte* del sidebar lateral para roles `admin` y `operator`.
   - Agregado enlace bidireccional entre el reporte analítico tabular y el tablero gráfico.

---

## ✅ Verificación

- Pruebas específicas: `transactions/tests/test_scrum_152_dashboard_profits.py` (**3/3 OK**).
- Suite combinada analítica (SCRUM-151 + SCRUM-152 + SCRUM-153): **30/30 OK**.
- Suite global completa: **862/862 tests OK** (`0` fallos, `0` errores).
- Compilación HTML Sphinx finalizada (`build succeeded`, `0` advertencias en `transactions`).
