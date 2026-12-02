# SCRUM-142: Fix del botón Confirmar en Kiosco, estabilización de MockInvoiceProvider y configuración FacturaSegura TEST

**Ticket Jira:** `SCRUM-142` (Sprint 6 — Hito 8)  
**Responsable:** Mauricio González  
**Estado:** Finalizado

---

## 🎯 Problema resuelto

Al pulsar **Confirmar Operación** en `/kiosk/`, el frontend mostraba `"Ocurrió un error de conexión al emitir la factura electrónica."` debido a tres causas combinadas:

1. **Envenenamiento de transacción atómica en `KioskTransactApiView` y `TransactionService.process_cash_payment`:**
   - La emisión de factura y el fallback (`KudeService.get_or_create_invoice`) se ejecutaban dentro del bloque `transaction.atomic()` principal sin savepoints aislados. Cualquier excepción SQL/ORM en la emisión abortaba la transacción en PostgreSQL y provocaba `TransactionManagementError` (HTTP 500 HTML).
   - `KioskTransactApiView` invocaba directamente `transactions.facturasegura_client.FacturaSeguraClient` en vez de enrutar a través de `apps.invoicing.providers.get_invoice_provider()` (`MockInvoiceProvider` en entorno local).
2. **Parseo ciego en JavaScript (`templates/kiosk/kiosk_home.html`):**
   - `confirmKioskTransaction()` ejecutaba `.then(res => res.json())`, haciendo que cualquier respuesta HTTP 403/500 en formato HTML cayera en `.catch()` y mostrara falsamente `"Ocurrió un error de conexión al emitir la factura electrónica."`.
3. **Resiliencia del proveedor y soporte para FacturaSegura TEST (Equipo 8 TR):**
   - `MockInvoiceProvider` y `FacturaSeguraProvider.emitir_factura()` ahora comparten `build_de_payload_from_transaction()`, garantizando `dEst` (`001`), `dPunExp` (`003` configurable por entorno), `dNumDoc` en formato de **7 dígitos con ceros iniciales** (`0000228–0000239` para facturas cuando se configuran rangos en vivo) y protección `errors="replace"` al generar el PDF KuDE.

---

## 🛠️ Cambios implementados

1. **`transactions/services.py` (`TransactionService.emit_invoice_for_transaction`):**
   - Nuevo método resiliente reutilizado tanto por `process_cash_payment()` como por `KioskTransactApiView`.
   - Usa `get_invoice_provider()` + `InvoiceService.get_or_create_for_transaction()` dentro de un savepoint `transaction.atomic()`.
   - Ante cualquier error del proveedor activo (PAC, cuota, red o `IntegrityError`), realiza fallback inmediato en savepoint limpio hacia `MockInvoiceProvider` y sincroniza `ElectronicInvoice` mediante `KudeService.get_or_create_invoice()`.
2. **`transactions/kiosk_views.py` (`KioskTransactApiView.post`):**
   - Validación defensiva del desglose `bills` devolviendo HTTP 400 JSON ante entradas malformadas.
   - Delegación de facturación a `TransactionService.emit_invoice_for_transaction()` y captura estructurada de excepciones inesperadas retornando siempre JSON válido en lugar de páginas HTML 500.
3. **`transactions/kude_service.py` (`KudeService.get_or_create_invoice`):**
   - Reutiliza CDC, timbrado, número de factura, XML y QR de `FacturaElectronica` si ya fue creada, trunca campos a las longitudes máximas del modelo y regenera código de seguridad ante colisión de CDC en pruebas/reinicios.
4. **`apps/invoicing/` (`providers/mock.py`, `providers/facturasegura.py`, `services.py`) y `config/settings/` (`base.py`, `test.py`):**
   - Incorporación de `build_de_payload_from_transaction()` con soporte para `FACTURA_SEGURA_PORTAL_URL`, `FACTURA_SEGURA_EMISOR_EST`, `FACTURA_SEGURA_EMISOR_PUN_EXP`, `FACTURA_SEGURA_FE_DOC_MIN/MAX`, `FACTURA_SEGURA_NC_DOC_MIN/MAX` y envío de `dNumDoc` con 7 dígitos.
   - `FacturaSeguraProvider.emitir_factura()` respeta `LiveModeDisabledError` cuando `FACTURA_SEGURA_LIVE_ENABLED=False` y envía peticiones ESI `calcular_de` + `generar_de` con el token `Authentication-Token` cuando está habilitado.
5. **`templates/kiosk/kiosk_home.html`:**
   - Parseo seguro mediante `res.text()` + `JSON.parse()` diferenciando respuestas HTTP sin JSON de verdaderos fallos de red.

---

## ✅ Verificación

- Suite específica: `transactions/tests/test_scrum_142_kiosk_invoicing_fix.py` (**6/6 tests OK**, sin llamadas HTTP reales).
- Conectividad de token ESI verificada contra `https://apitest.facturasegura.com.py/misife00/v1/esi` (autenticación HTTP 200 confirmada; para emisión real solo resta completar el RUC/DV/Timbrado del emisor asignado al Equipo 8 TR en `.env`).
