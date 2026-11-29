# SCRUM-136: Selector Dinámico Multidivisa y Cotización Cruzada en Kiosco

## Información General

| Campo | Valor |
|-------|-------|
| **Ticket** | SCRUM-136 |
| **Título** | Selector dinámico multidivisa y cotización cruzada en Kiosko |
| **Rama** | `feature/SCRUM-136` |
| **Base** | `develop` |
| **Fecha** | 2026-11-28 |
| **Estado** | Finalizado |
| **Resuelto con IA** | Sí (Antigravity) |

---

## Descripción del Trabajo

Modificar `transactions/kiosk_views.py` y `templates/kiosk/kiosk_home.html` para habilitar la selección dinámica de **cualquier divisa origen y cualquier divisa destino** habilitada en la plataforma (incluyendo moneda local `PYG` y divisas extranjeras como `USD`, `EUR`, `BRL`, `ARS`, etc.), calculando tasas directas, inversas y **cotizaciones cruzadas** vía moneda pivote con actualización reactiva instantánea en tiempo real.

---

## Archivos Modificados y Creados

### 1. `transactions/kiosk_views.py`
- **Nuevo motor `KioskQuoteResolver`:**
  - Encapsula en una única fuente de verdad la resolución de cotizaciones entre cualquier par `source_currency` → `target_currency` activo:
    - **Pares directos (`source → target`):** Aplica tasa de compra (`SELL` en base) con bonificación de spread y comisiones por segmento, tanto en modo monto entregado (`amount_mode='source'`) como monto deseado (`amount_mode='target'`).
    - **Pares inversos (`target → source`):** Ejemplo `PYG → USD` ingresando directamente el monto en guaraníes (`amount_mode='source'`) o el monto en divisas (`amount_mode='target'`).
    - **Cotización Cruzada (`Cross-Rate`) automática:** Cuando no existe tasa directa entre `source` y `target` (ej. `EUR → USD`, `BRL → EUR`, `GBP → CHF`), resuelve dinámicamente una moneda pivote puente (priorizando `PYG`, y evaluando otras divisas activas como `USD` o `EUR` en ausencia de pares contra PYG), calculando las dos piernas de conversión, la tasa cruzada oficial/neta, tasa inversa, comisiones proporcionales y desglose por pierna (`legs`).
  - Mantiene 100% compatibilidad retroactiva con los parámetros legados `currency` y `operation_type` (`BUY`/`SELL`).
- **`KioskHomeView`:**
  - Expone al frontend el catálogo completo de divisas activas (`all_currencies` y `currencies_json`), tasas vigentes contra `PYG` y pares iniciales por defecto (`default_source`, `default_target`).
- **`KioskQuoteApiView` y `KioskTransactApiView`:**
  - Integran `KioskQuoteResolver.calculate()` para garantizar paridad exacta entre el cálculo mostrado en pantalla y la transacción cambiaria liquidada con emisión inmediata de KuDE.

### 2. `templates/kiosk/kiosk_home.html`
- **Selector Dual Táctil (Origen ⇄ Destino):**
  - Dos grillas interactivas independientes (`#sourceCurrenciesGrid` y `#targetCurrenciesGrid`) para seleccionar cualquier divisa activa como origen ("Entrego") o destino ("Recibo").
  - Botón central táctil de inversión rápida (`#btnSwapCurrencies` / `⇄`) y auto-intercambio inteligente si se elige la misma divisa en ambos lados.
- **Dirección de Ingreso y Teclado Decimal:**
  - Toggle entre ingreso de monto en divisa origen (`Entrego`) o divisa destino (`Quiero Recibir`).
  - Botonera de montos rápidos contextuales (`#quickAmountsBar`) según la moneda activa.
  - Teclado táctil en pantalla ampliado con soporte de punto decimal (`.`) y entrada por teclado físico.
- **Actualización Reactiva y Visualización de Ruta Cruzada:**
  - Peticiones AJAX protegidas con contador secuencial (`quoteSeq`) para evitar condiciones de carrera ante pulsaciones rápidas.
  - Banner `#crossRateBanner` que muestra la ruta cruzada (ej. `EUR → PYG → USD`) y el detalle de cada pierna de conversión, formateando tasas y comisiones con la divisa y precisión correspondientes.

### 3. `transactions/tests/test_kiosk_multicurrency.py` (NUEVO)
- Suite de **10 pruebas unitarias e integración** (`KioskMultiCurrencyCrossRateTests`) cubriendo:
  - Renderizado de selectores multidivisa y swap en `/kiosk/`.
  - Rechazo de pares idénticos (`USD → USD`).
  - Cotizaciones directas e inversas en ambos modos (`source` y `target`).
  - Cotizaciones cruzadas vía `PYG` (`EUR → PYG → USD`, `BRL → PYG → EUR` con cliente VIP).
  - Cotización cruzada con moneda pivote alternativa (`GBP → USD → CHF` sin tasas contra PYG).
  - Formalización completa en `/kiosk/api/transact/` con persistencia en `Transaction` y emisión de KuDE.

---

## Verificación de Calidad

- Pruebas específicas de Kiosco (`test_kiosk_multicurrency`, `test_kiosk_kude`, `test_kiosk_cash_facturasegura`): **55/55 OK**.
- Suite global del proyecto y compilación Sphinx HTML ejecutadas y validadas sin errores ni advertencias.

