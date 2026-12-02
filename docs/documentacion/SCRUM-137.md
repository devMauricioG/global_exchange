# SCRUM-137: Servicio de Validación de Saldo en Caja y Asentamiento Atómico de Movimientos

## Información General

| Campo | Valor |
|-------|-------|
| **Ticket** | SCRUM-137 |
| **Título** | Servicio de validación de saldo en caja y asentamiento atómico de movimientos |
| **Rama** | `feature/SCRUM-137` |
| **Base** | `develop` |
| **Fecha** | 2026-12-02 |
| **Estado** | Finalizado |
| **Resuelto con IA** | Sí (Antigravity) |

---

## Descripción del Trabajo

Se extendió `transactions/services.py` y `apps/cash/services.py` para validar previamente la disponibilidad de **saldo monetario** y **denominaciones físicas** en el `TurnoCaja` (`CashShift`) antes de liquidar una operación en efectivo, y se conectó el módulo de Kiosco (`/kiosk/` y `/kiosk/api/transact/`) directamente al ciclo de vida del `TurnoCaja` para asentar atómicamente los movimientos de ingreso (`TRANSACTION_IN`) y egreso (`TRANSACTION_OUT`) en `MovimientoCaja` (`CashMovement`).

---

## Archivos Modificados y Creados

### 1. `transactions/services.py`

- **Nuevos helpers y métodos en `TransactionService`:**
  - `resolve_active_cash_shift(shift=None, cashier=None, prefer_kiosk=False)`: Resuelve y valida un `CashShift` en estado `OPEN` a partir de instancia, `CashRegister`, ID, `shift_number`, `register_code` o inferencia por cajero/kiosco.
  - `check_cash_shift_availability(...)`: Pre-validación de solo lectura que comprueba:
    1. Que el turno esté abierto (`CashShiftError` en caso contrario).
    2. Que el saldo en `TurnoCaja` para la divisa de salida cubra el monto a dispensar (`InsufficientCashBalanceError` si falta saldo).
    3. Si existe inventario físico en `BanknoteInventory` (`LocationType.REGISTER`) o en `denominations_breakdown_json`, que las piezas disponibles por denominación permitan componer exactamente la entrega solicitada (`_compute_denomination_breakdown`).
- **Extensión de `TransactionService.process_cash_payment(...)`:**
  - Ejecuta bloqueo pesimista (`select_for_update()`) sobre `Transaction` y `CashShift` dentro de `@transaction.atomic`.
  - Invoca `check_cash_shift_availability(...)` **antes** de crear movimientos o alterar el estado de la transacción.
  - Soporta divisas explícitas (`currency_in`, `currency_out`), `pasarela_pago` configurable (`'EFECTIVO'` o `'KIOSK_EFECTIVO'`) y detección de acreditaciones presenciales en ventanilla/caja.
  - Sincroniza atómicamente `BanknoteInventory`, `BanknoteMovement` y `ShiftDenominationCount` vía `InventoryService.register_exchange_operation` cuando la caja gestiona inventario de billetes.

### 2. `apps/cash/services.py`

- **`CashService.register_movement(...)`:**
  - Bloqueo pesimista sobre `CashShift` (`select_for_update`) y fallback seguro de `cashier` hacia `locked_shift.cashier` para operaciones de terminal de autoservicio.
- **`CashService.register_transaction_cash(...)`:**
  - Soporte explícito de `currency_in` y `currency_out` para pares bidireccionales y cruzados desde Kiosco.
  - Trazabilidad del canal `[Kiosco]` e identificación de `codigo_referencia` en el concepto del movimiento.

### 3. `transactions/kiosk_views.py` y `templates/kiosk/kiosk_home.html`

- **`KioskHomeView.get()` y `templates/kiosk/kiosk_home.html`:**
  - Expone los turnos abiertos (`open_cash_shifts` / `active_cash_shift`) y muestra la caja conectada en la cabecera del Kiosco (con selector si hay más de un turno abierto, o alerta si existen cajas configuradas sin turno abierto).
- **`KioskTransactApiView.post()`:**
  - Conecta las operaciones en efectivo de `/kiosk/api/transact/` con `TransactionService.check_cash_shift_availability()` y `TransactionService.process_cash_payment()`.
  - Bloquea preventivamente (HTTP 400) si existen cajas activas sin turno abierto, si el turno tiene saldo insuficiente o si faltan denominaciones físicas, garantizando rollback atómico completo.
  - Retorna metadatos del turno conectado (`cash_shift_id`, `cash_shift_number`, `cash_register_code`, `cash_movements_count`).

### 4. `templates/cash/dashboard.html` y `templates/cash/shift_detail.html`

- Enlace directo al detalle de la transacción (`transactions:detail`) desde la tabla de movimientos del turno activo y del acta de arqueo, permitiendo visualizar de inmediato las operaciones liquidadas en Kiosco.

### 5. `transactions/tests/test_scrum_137_cash_kiosk_validation.py` (NUEVO)

- Suite de **6 pruebas unitarias e integración** cubriendo:
  1. Validación de saldo y combinabilidad exacta de denominaciones en `BanknoteInventory`.
  2. Validación de denominaciones desde `denominations_breakdown_json`.
  3. Sincronización atómica de `CashMovement`, `BanknoteInventory`, `BanknoteMovement` y `ShiftDenominationCount`.
  4. Bloqueo en `/kiosk/api/transact/` cuando hay cajas configuradas pero ningún turno abierto.
  5. Flujo integral `PYG -> USD` en Kiosco impactando `CashShift`, saldos en tiempo real y visibilidad en `/cash/` y `/cash/shifts/<pk>/`.
  6. Rollback total en `/kiosk/api/transact/` ante saldo o denominaciones insuficientes.

---

## Verificación de Calidad

- Pruebas específicas de SCRUM-137 (`test_scrum_137_cash_kiosk_validation`): **6/6 OK**.
- Suite global del proyecto: **707 tests aprobados al 100% (OK)** sin regresiones.
- Compilación Sphinx HTML ejecutada con `-W` (modo estricto): `build succeeded` sin errores ni advertencias.
