# SCRUM-145: Restricción de Efectivo en Órdenes Web y Visibilidad Clara de Kiosco para Clientes

## Información General

| Campo | Valor |
|-------|-------|
| **Ticket** | SCRUM-145 |
| **Título** | Restricción de efectivo en órdenes web y visibilidad clara de Kiosko para clientes |
| **Rama** | `feature/SCRUM-145` |
| **Base** | `develop` |
| **Fecha** | 2026-11-29 |
| **Estado** | Finalizado |
| **Resuelto con IA** | Sí (Antigravity) |

---

## Descripción del Trabajo

Modificar `payments/forms.py` y las vistas/formularios de transacciones web para excluir el método de pago en efectivo (`EFECTIVO`) cuando el cliente opera online, reservando las operaciones en efectivo exclusivamente para el canal presencial del Kiosco (`/kiosk/`), y añadir en el menú y panel del cliente un acceso/banner visible hacia el Kiosco Presencial.

---

## Archivos Modificados y Creados

### 1. `payments/forms.py`
- **`PaymentMethodForm.__init__`:**
  - Filtra `self.fields['tipo_medio'].choices` para excluir `PaymentMethod.TipoMedio.EFECTIVO` en el canal web (formularios web y endpoint `PaymentMethodListCreateAPIView`).

### 2. `transactions/forms.py`
- **`TransactionOrderForm.__init__`:**
  - Excluye `PaymentMethod.TipoMedio.EFECTIVO` del queryset de `medio_pago_origen`, evitando que el cliente seleccione o envíe un medio en efectivo al formalizar órdenes cambiarias online.

### 3. `transactions/views.py`
- **`TransactionCreateView.get()`:**
  - Excluye `EFECTIVO` al resolver el medio de pago predeterminado (`default_payment`) para no preseleccionar efectivo en el formulario web.
- **`TransactionCreateApiView.post()`:**
  - Valida explícitamente que `medio_pago_id` no corresponda a `PaymentMethod.TipoMedio.EFECTIVO`; en caso contrario retorna HTTP `400` con un mensaje orientando al usuario hacia el Kiosco de Autoservicio Presencial.

### 4. `templates/base.html`, `templates/home.html` y `templates/transactions/transaction_create.html`
- **`templates/base.html`:**
  - Actualización del enlace de navegación principal a `🏧 Kiosco Presencial` (`{% url 'kiosk:home' %}`).
- **`templates/home.html`:**
  - Nuevo banner destacado **Kiosco de Autoservicio Presencial** visible para clientes (`not user.is_staff and not user.is_superuser`) con botón directo **Ir al Kiosco →**.
- **`templates/transactions/transaction_create.html`:**
  - Nota informativa debajo del selector de medio de pago origen indicando el acceso al **Kiosco Presencial** para operaciones en efectivo.

### 5. `transactions/tests/test_scrum_145_cash_web_restriction.py` (NUEVO)
- Suite de **8 pruebas unitarias e integración** (`CashWebRestrictionAndKioskVisibilityTests`):
  1. `test_payment_method_form_excludes_efectivo_choice_and_rejects_post`
  2. `test_payment_method_api_rejects_efectivo_creation`
  3. `test_transaction_order_form_excludes_efectivo_queryset_and_rejects_id`
  4. `test_transaction_create_view_ignores_efectivo_default_and_shows_kiosk_link`
  5. `test_transaction_confirm_view_blocks_efectivo_order`
  6. `test_transaction_create_api_rejects_efectivo_payment_method`
  7. `test_client_home_and_menu_show_kiosk_presencial_banner_and_link`
  8. `test_staff_home_hides_client_kiosk_banner`

---

## Verificación de Calidad

- Pruebas específicas de SCRUM-145 (`test_scrum_145_cash_web_restriction`): **8/8 OK**.
- Suite global del proyecto: **691/691 tests OK** sin regresiones.
- Compilación Sphinx HTML ejecutada con `-W` (modo estricto): `build succeeded` sin errores ni advertencias.
