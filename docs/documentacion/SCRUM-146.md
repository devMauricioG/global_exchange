# SCRUM-146: Fix del Botón Eliminar Cliente con Confirmación y Baja Lógica Segura

## Información General

| Campo | Valor |
|-------|-------|
| **Ticket** | SCRUM-146 |
| **Título** | Fix del botón eliminar cliente con confirmación y baja lógica segura |
| **Rama** | `feature/SCRUM-146` |
| **Base** | `develop` |
| **Fecha** | 2026-11-29 |
| **Estado** | Finalizado |
| **Resuelto con IA** | Sí (Antigravity) |

---

## Descripción del Trabajo

Reparar la vista `ClienteDeleteView` en `customers/views.py` (así como la API REST `ClienteDetailAPIView.delete`) y su plantilla de confirmación (`templates/customers/cliente_confirm_delete.html`) para:
1. Corregir el evento JavaScript del botón de confirmación que deshabilitaba el botón en el evento `click` antes de enviar el formulario, bloqueando el `POST`.
2. Detectar si el cliente posee transacciones, cuentas (`PaymentMethod` / `ReceivingMethod`) o asignaciones (`CustomerUserAssignment`) vinculadas y ejecutar **inactivación lógica (`is_active=False`)** en lugar de eliminación física, evitando excepciones `ProtectedError` / `IntegrityError` de clave foránea.

---

## Archivos Modificados y Creados

### 1. `customers/views.py`
- **`_get_cliente_linked_summary(cliente)`:**
  - Evalúa conteos de transacciones (`transacciones`), medios de pago (`medios_pago`), medios de acreditación (`medios_acreditacion`) y asignaciones de usuario (`assignments`).
- **`_safe_delete_or_inactivate_cliente(cliente)`:**
  - Si existen registros vinculados (o ante un `ProtectedError` / `IntegrityError` defensivo), actualiza `cliente.is_active = False` preservando integridad referencial e historial.
  - Si no existen vínculos, ejecuta eliminación física `cliente.delete()`.
- **`ClienteDeleteView`:**
  - `get_context_data()` expone `has_linked_records` y conteos a la plantilla de confirmación.
  - `post()` invoca `_safe_delete_or_inactivate_cliente()` y emite el mensaje flash correspondiente.
- **`ClienteDetailAPIView.delete()`:**
  - Aplica la misma lógica segura vía `_safe_delete_or_inactivate_cliente()` y retorna `deleted_physically` e `is_active` en la respuesta JSON.

### 2. `templates/customers/cliente_confirm_delete.html`
- Muestra aviso contextual claro cuando `has_linked_records` es verdadero, informando los vínculos detectados y que se ejecutará una **baja lógica segura (`is_active = False`)** con el botón `🚫 Confirmar Baja Lógica`.
- Corrige el script JS de confirmación moviendo la deshabilitación del botón al evento `submit` del formulario (`#deleteCustomerForm`) en lugar del evento `click` del botón, permitiendo el envío correcto del formulario POST.

### 3. `customers/tests_scrum_146_safe_delete.py` (NUEVO)
- Suite de **5 pruebas unitarias e integración** (`SafeCustomerDeleteTests`):
  1. `test_delete_unlinked_cliente_performs_physical_delete`
  2. `test_delete_cliente_with_transaction_performs_logical_inactivation`
  3. `test_delete_cliente_with_only_payment_method_or_assignment_inactivates`
  4. `test_api_delete_cliente_with_linked_records_inactivates_safely`
  5. `test_api_delete_unlinked_cliente_deletes_physically`

---

## Verificación de Calidad

- Pruebas específicas de SCRUM-146 (`customers.tests_scrum_146_safe_delete`): **5/5 OK**.
- Suite global del proyecto: **688/688 tests OK** sin regresiones.
- Compilación Sphinx HTML ejecutada con `-W` (modo estricto): `build succeeded` sin errores ni advertencias.
