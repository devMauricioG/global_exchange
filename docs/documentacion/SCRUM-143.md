# SCRUM-143: Protocolo de contingencia fiscal y encolado de reintentos para SIFEN

**Ticket Jira:** `SCRUM-143` (Sprint 6 — Hito 8)  
**Responsable:** Mauricio González  
**Estado:** Finalizado

---

## 🎯 Problema resuelto

En operaciones presenciales (Kiosco o Ventanilla de Caja), una caída temporal o timeout de la API real de **FacturaSegura** / **SIFEN** no debe bloquear la entrega del efectivo ni el asentamiento de movimientos en el `TurnoCaja`. Se requería un protocolo formal de contingencia fiscal que emitiera el comprobante en estado `CONTINGENCIA` y encolara su reenvío diferido.

---

## 🛠️ Solución implementada

1. **Estado `CONTINGENCIA` y cola persistente `InvoiceRetryQueue` (`apps/invoicing/models.py`, `types.py`, `transactions/models.py`):**
   - Incorporado `FacturaElectronica.EstadoSifen.CONTINGENCIA` (`ElectronicInvoice.EstadoSifen.CONTINGENCIA` en legado y `EstadoSifenEnum.CONTINGENCIA` en DTOs).
   - Creado el modelo `InvoiceRetryQueue` con estados `PENDIENTE`, `PROCESANDO`, `SINCRONIZADA`, `AGOTADA`, contador `attempts`/`max_attempts`, backoff exponencial (`next_retry_at`: 1m a 60m), traza `last_error` y `payload_snapshot` con `iTipEmi='2'` (Contingencia SIFEN).
   - Generadas las migraciones `invoicing/0002_alter_facturaelectronica_estado_sifen_and_more.py` y `transactions/0006_alter_electronicinvoice_estado.py`.

2. **Servicio `InvoiceContingencyService` (`apps/invoicing/services.py`):**
   - `register_contingency()`: genera CDC de 44 dígitos bajo tipo de emisión `2`, XML firmado y KuDE PDF provisionales sin bloquear la operación en efectivo, dejando la factura en `CONTINGENCIA` y creando el trabajo pendiente en `InvoiceRetryQueue`.
   - `sync_contingency_invoice()`: reintenta de forma atómica con bloqueo pesimista (`select_for_update`), promueve `FacturaElectronica` y `ElectronicInvoice` a `APROBADO` al recuperarse SIFEN, o reprograma con backoff exponencial hasta `AGOTADA`.
   - `process_retry_queue()`: procesa en lote las facturas listas para reintento.

3. **Integración en liquidación Kiosco y Caja (`transactions/services.py`, `transactions/kiosk_views.py`, `templates/kiosk/kiosk_home.html`):**
   - En `TransactionService.emit_invoice_for_transaction()`, cuando `FACTURA_SEGURA_LIVE_ENABLED=True` o `FacturaSeguraProvider` falla/no responde, la transacción se completa (`COMPLETADA`), los `CashMovement` (`IN`/`OUT`) permanecen asentados en el `CashShift` y la factura se registra automáticamente en `CONTINGENCIA` + `InvoiceRetryQueue`.
   - El modal del Kiosco informa al usuario sin alertas de bloqueo que la operación fue liquidada y el comprobante quedó en contingencia encolada.

4. **Tablero operativo, AJAX, Admin y CLI (`apps/invoicing/views.py`, `urls.py`, `admin.py`, `management/commands/sync_sifen_contingencies.py`, `templates/invoicing/contingency_dashboard.html`):**
   - Tablero `/invoicing/contingencia/` accesible para roles `admin`, `operator` y `cajero` desde el sidebar (`🧾 Contingencia SIFEN`), con botón de procesamiento masivo (`POST /invoicing/contingencia/sync-all/`) y reintento individual vía `invoicing:sync_sifen`.
   - Panel `InvoiceRetryQueueAdmin` con acción masiva de reintento y comando CLI `python manage.py sync_sifen_contingencies [--limit N] [--force]`.

---

## ✅ Verificación

- Pruebas específicas: `apps/invoicing/tests/test_scrum_143_contingency.py` (**4/4 OK**).
- Suite global completa: **766/766 tests OK** (`0` fallos, `0` errores, sin llamadas HTTP reales).
