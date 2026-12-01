# SCRUM-138: Vinculación y Visualización Compartida de Transacciones entre Usuario y Cliente

## Información General

| Campo | Valor |
|-------|-------|
| **Ticket** | SCRUM-138 |
| **Título** | Vinculación y visualización compartida de transacciones entre Usuario y Cliente |
| **Rama** | `feature/SCRUM-138` |
| **Base** | `develop` |
| **Fecha** | 2026-11-29 |
| **Estado** | Finalizado |
| **Resuelto con IA** | Sí (Antigravity) |

---

## Descripción del Trabajo

Ajustar `transactions/kiosk_views.py` para que al identificar al cliente por RUC/CI se detecte su relación en `CustomerUserAssignment` y se popule `transaction.user`, permitiendo ver la orden en `transaction_list.html` tanto por el usuario autenticado como por operadores. Adicionalmente, se expanden las reglas de visibilidad en `TransactionListView`, `TransactionDetailView` y `TransactionPaymentCheckoutView` para que un usuario vinculado vía `CustomerUserAssignment` pueda ver las transacciones del cliente asociado.

---

## Archivos Modificados y Creados

### 1. `transactions/kiosk_views.py`

- **Nuevo helper `_get_primary_customer_assignment(cliente)`:**
  - Busca la asignación activa principal (o más reciente) en `CustomerUserAssignment` para un cliente dado.
  - Prioriza `is_primary_representative=True` y luego ordena por `assigned_at` descendente.

- **Nuevo helper `_resolve_kiosk_transaction_user(request, cliente)`:**
  - Resuelve el usuario Django a asociar en `Transaction.usuario` para operaciones de Kiosco con la siguiente prioridad:
    1. Si el usuario autenticado tiene asignación activa con el cliente → se usa ese usuario.
    2. Si el cliente tiene una relación activa en `CustomerUserAssignment` → se popula con el usuario vinculado principal.
    3. Si hay usuario autenticado (ej. operador) → se usa `request.user`; si es anónimo → `None`.

- **`KioskCustomerLookupApiView`:**
  - Ahora retorna `has_linked_user`, `linked_user_id` y `linked_username` en la respuesta JSON cuando se encuentra el cliente, informando al frontend si existe un usuario vinculado.

- **`KioskTransactApiView.post()`:**
  - Invoca `_resolve_kiosk_transaction_user()` antes de crear la transacción y asigna `tx.usuario = tx_user`.
  - La respuesta de éxito incluye `usuario_id` y `usuario_username`.

### 2. `transactions/views.py`

- **Nuevo helper `_get_user_transaction_visibility_filter(request, cliente)`:**
  - Construye un filtro `Q` de visibilidad que incluye:
    - `Q(usuario=request.user)` — transacciones donde el usuario figura como registrante.
    - `Q(cliente__assignments__user=request.user, cliente__assignments__is_active=True)` — transacciones de clientes vinculados al usuario vía `CustomerUserAssignment`.
    - `Q(cliente=cliente)` — transacciones del cliente activo en sesión (si existe).

- **`TransactionListView.get_queryset()` y `get_context_data()`:**
  - Usa `has_role()` para detectar admin/operator además de `is_staff`/`is_superuser`.
  - Agrega `'usuario'` al `select_related` para evitar consultas N+1.
  - Para usuarios no-staff, aplica `_get_user_transaction_visibility_filter()` con `.distinct()` en lugar de filtrar solo por `cliente`.

- **`TransactionDetailView.get_queryset()`:**
  - Mismo patrón de visibilidad expandida: permite acceso a usuarios cuyo `usuario` coincida o que tengan un `CustomerUserAssignment` activo con el cliente de la transacción.

- **`TransactionPaymentCheckoutView.get_queryset()`:**
  - Mismo patrón de visibilidad expandida para consistencia con DetailView y ListView.

### 3. `templates/transactions/transaction_list.html`

- Añade una línea secundaria debajo del código de referencia mostrando `{{ tx.cliente.nombre }}` y, si existe `tx.usuario`, el nombre de usuario: `· {{ tx.usuario.username }}`.

### 4. `transactions/tests/test_scrum_138_kiosk_user_link.py` (NUEVO)

- Suite de **4 pruebas unitarias e integración** (`KioskUserCustomerLinkTests`) cubriendo:
  1. **`test_kiosk_lookup_detects_customer_user_assignment`** — Verifica que `/kiosk/api/customer-lookup/` retorne `has_linked_user`, `linked_user_id` y `linked_username`.
  2. **`test_kiosk_transact_populates_transaction_user_from_assignment_when_anonymous`** — Verifica que `tx.usuario` se popula desde `CustomerUserAssignment` en un terminal anónimo.
  3. **`test_kiosk_transact_prefers_authenticated_assigned_user`** — Verifica que un apoderado autenticado con asignación activa obtiene `tx.usuario` correcto.
  4. **`test_shared_visibility_in_transaction_list_and_detail_for_user_and_operator`** — Test de aislamiento IDOR completo: usuario vinculado ve la orden, operador ve la orden, usuario no relacionado no ve la orden y obtiene 404 en el detalle.

---

## Verificación de Calidad

- Pruebas específicas de SCRUM-138 (`test_scrum_138_kiosk_user_link`): **4/4 OK**.
- Suite global del proyecto: **687 tests aprobados al 100% (OK)** sin regresiones.
- Compilación Sphinx HTML ejecutada con `-W` (modo estricto): `build succeeded` sin errores ni advertencias.
