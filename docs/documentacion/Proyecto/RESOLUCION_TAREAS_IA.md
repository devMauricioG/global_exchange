# Registro de Tareas Resueltas con Asistencia de IA

Este documento recopila de manera ordenada las tareas desarrolladas con asistencia de herramientas de Inteligencia Artificial (Antigravity IDE / Gemini / Claude) para los Hitos 1 y 2 del proyecto **Global Exchange**, cumpliendo con los lineamientos de transparencia técnica y buenas prácticas de ingeniería de software.

---

## 📑 Índice de Tareas Desarrolladas

| Ticket Jira | Título de la Tarea | Sprint | Responsable / Rol | Estado |
| :--- | :--- | :---: | :--- | :---: |
| **SCRUM-26** | Vinculación automática de ID Keycloak a Ficha Cliente | Sprint 1 | Pablo Elizeche | Finalizado |
| **SCRUM-27** | Vistas y Endpoints para CRUD de Clientes con Filtros | Sprint 1 | Pablo Elizeche | Finalizado |
| **SCRUM-28** | Plantilla Base y Menú Dinámico según Roles JWT | Sprint 1 | Pablo Elizeche | Finalizado |
| **SCRUM-29** | Interfaces Gráficas para Gestión de Clientes | Sprint 1 | Pablo Elizeche | Finalizado |
| **SCRUM-30** | Pruebas Unitarias para CRUD de Clientes y Autenticación | Sprint 1 | Pablo Elizeche | Finalizado |
| **SCRUM-31** | Configuración de Sphinx y Bitácora IA (docs/chat_ia.md) | Sprint 1 | Felipe Rivas / Pablo Elizeche | Finalizado |
| **SCRUM-41** | Estandarización de Comandos de Tests y Cobertura en README | Sprint 2 | Pablo Elizeche | Finalizado |
| **SCRUM-42** | Actualización de Documentos de Diseño UML y Casos de Prueba | Sprint 2 | Pablo Elizeche | Finalizado |
| **SCRUM-43** | Documentación de Docstrings en Código Fuente y Sphinx | Sprint 2 | Pablo Elizeche | Finalizado |
| **SCRUM-55** | CRUD de Medios de Pago de Clientes (payments) | Sprint 2 | Pablo Elizeche | Finalizado |
| **SCRUM-50** | Modelos de Datos para Monedas, Tasas de Cambio y Comisiones (rates) | Sprint 2 | Pablo Elizeche | Finalizado |
| **SCRUM-56** | Suite de Pruebas Unitarias e Integración para Monedas, Cotizaciones, Comisiones, Medios de Pago, Usuarios y Clientes | Sprint 2 | Equipo de Desarrollo | Finalizado |
| **SCRUM-92** | Modelado de Pasarela y Servicio de Webhook de Stripe en `payments/` | Sprint 4 | Mauricio González | Finalizado |
| **SCRUM-93** | Servicio de Simulación y Confirmación Bancaria Local SIPAP | Sprint 4 | Mauricio González | Finalizado |
| **SCRUM-94** | Orquestación en TransactionService para Transición Atómica de Pago y Liquidación | Sprint 4 | Mauricio González | Finalizado |
| **SCRUM-95** | Vistas e Interfaces de Usuario para Pago en Línea y Confirmación Bancaria | Sprint 4 | Mauricio González | Finalizado |
| **SCRUM-104** | Suite de Pruebas Unitarias automatizadas para Pagos, MFA, Notificaciones y RBAC | Sprint 4 | Mauricio González | Finalizado |
| **SCRUM-105** | Actualización de Documentación de Diseño UML (Clases, Paquetes, Casos de Prueba) y ERS v3.4 | Sprint 4 | Mauricio González | Finalizado |
| **SCRUM-106** | Generación de docstrings Sphinx, actualización de docs/chat_ia.md y etiquetado Git Tag v4.0.0-sprint4 | Sprint 4 | Mauricio González | Finalizado |
| **SCRUM-121** | Terminal Táctil /kiosk/ y Consulta, Visualización y Descarga de KuDE PDF y XML | Hotfix / Sprint 4 | Mauricio González | Finalizado |
| **SCRUM-122** | Protocolo de Cuota y FacturaSeguraClient con Reserva Blindada de 10 Pruebas y KioskCashService | Sprint 4 / Kiosk | Mauricio González | Finalizado |
| **SCRUM-114** | Modelado de datos para Cajas, Turnos y Movimientos de Efectivo en `apps/cash/` | Sprint 5 / Cajas | Pablo Elizeche | Finalizado |
| **SCRUM-115** | Vistas y formularios para Apertura, Registro de Efectivo y Cierre con Arqueo de Caja | Sprint 5 / Cajas | Pablo Elizeche | Finalizado |
| **SCRUM-116** | Configuración de Rol Cajero, permisos RBAC, blindaje de vistas y Módulo de Inventario de Billetes | Sprint 5 / Cajas | Pablo Elizeche | Finalizado |
| **SCRUM-117** | Arquitectura desacoplada para Facturación Electrónica (InvoiceProvider y MockInvoiceProvider) | Sprint 5 / Invoicing | Mauricio González | Finalizado |
| **SCRUM-118** | Modelado de Factura Electrónica y persistencia de CDC, estados SIFEN, KuDE PDF y XML | Sprint 5 / Invoicing | Mauricio González | Finalizado |
| **SCRUM-119** | Vistas y Endpoints para Consulta, Visualización y Descarga de KuDE PDF y XML | Sprint 5 / Invoicing | Mauricio González | Finalizado |
| **SCRUM-120** | Protocolo de Cuota y Cliente Real FacturaSeguraClient con Reserva Blindada de 10 Pruebas | Sprint 5 / Invoicing | Mauricio González | Finalizado |
| **SCRUM-123** | Orquestación transaccional atómica de operaciones en efectivo con caja y facturación | Sprint 5 / Cajas | Armando Machuca | Finalizado |
| **SCRUM-136** | Selector dinámico multidivisa y cotización cruzada en Kiosko | Sprint 5 / Kiosk | Armando Machuca | Finalizado |
| **SCRUM-138** | Vinculación y visualización compartida de transacciones entre Usuario y Cliente | Sprint 5 / Kiosk | Armando Machuca | Finalizado |
| **SCRUM-145** | Restricción de efectivo en órdenes web y visibilidad clara de Kiosco para clientes | Sprint 5 / Kiosk | Armando Machuca | Finalizado |
| **SCRUM-146** | Fix del botón eliminar cliente con confirmación y baja lógica segura | Sprint 5 / Clientes | Armando Machuca | Finalizado |
| **SCRUM-137** | Servicio de validación de saldo en caja y asentamiento atómico de movimientos | Sprint 6 / Kiosko-Caja | Mauricio González | Finalizado |
| **SCRUM-142** | Fix del botón de confirmar en Kiosko, estabilización de MockInvoiceProvider y soporte FacturaSegura TEST | Sprint 6 / Kiosko-SIFEN | Mauricio González | Finalizado |
| **SCRUM-143** | Protocolo de contingencia fiscal y encolado de reintentos para SIFEN | Sprint 6 / Invoicing-SIFEN | Mauricio González | Finalizado |


---

## 🛠️ Detalle Ordenado por Tarea

---

### 1. SCRUM-26: Lógica de vinculación automática de ID de Keycloak a la ficha de Cliente en Django

* **Objetivo:** Interceptar el inicio de sesión exitoso vía Keycloak OIDC para sincronizar o crear automáticamente la ficha de cliente en Django mediante el identificador único inmutable (`sub`).
* **Aportes y Solución con IA:**
  * Diseño del manejador de señales `user_logged_in` en `customers/signals.py` y `customers/services.py` para desacoplar la lógica de autenticación del modelo de dominio.
  * Estrategia de vinculación bidireccional: búsqueda primaria por `keycloak_id` (`sub`) y secundaria por correo electrónico institucional con fallback controlado.
  * Cobertura de pruebas unitarias automatizadas para casos límite (usuarios preexistentes, nuevos registros, actualización de metadatos).
* **Archivos intervenidos:**
  * `customers/signals.py`
  * `customers/services.py`
  * `customers/apps.py`
  * `customers/tests.py`

---

### 2. SCRUM-27: Implementación de vistas/endpoints para el CRUD de Clientes con filtros por segmento

* **Objetivo:** Construir tanto las vistas basadas en clases (CBVs) como la API REST para listar, crear, consultar detalle, actualizar y eliminar clientes, con filtros avanzados por segmento y búsqueda por documento/RUC.
* **Aportes y Solución con IA:**
  * Implementación de vistas CBVs robustas: `ClienteListView`, `ClienteDetailView`, `ClienteCreateView`, `ClienteUpdateView` y `ClienteDeleteView`.
  * Filtros dinámicos por `segmento` (Minorista, Mayorista, Corporativo, VIP) y búsqueda difusa/exacta por término de texto en `nombre`, `ruc` y `correo`.
  * Exposición de endpoints RESTful con serialización limpia y validación de datos para integración externa.
  * Inclusión de docstrings estructurados compatibles con Sphinx.
* **Archivos intervenidos:**
  * `customers/views.py`
  * `customers/forms.py`
  * `customers/urls.py`
  * `customers/tests.py`

---

### 3. SCRUM-28: Desarrollo de plantilla base con Menú Principal dinámico según roles de JWT

* **Objetivo:** Diseñar la estructura base de interfaz web y programar un motor de renderizado condicional en la barra de navegación basado en los roles y privilegios extraídos del token JWT de Keycloak.
* **Aportes y Solución con IA:**
  * Implementación del Context Processor `auth_roles` (`authentication/context_processors.py`) para inyectar de forma transversal los roles y permisos del usuario activo en todas las plantillas.
  * Creación de Template Tags personalizados (`authentication/templatetags/auth_tags.py`): tags `has_role`, `has_any_role` y filtros de verificación de claims.
  * Maquetación de `templates/base.html` con navbar reactivo, badge de rol de usuario, dropdown de perfil y elementos de navegación visibles exclusivamente a roles autorizados (Admin, Operador, Auditor, Cliente).
* **Archivos intervenidos:**
  * `authentication/context_processors.py`
  * `authentication/templatetags/auth_tags.py`
  * `templates/base.html`
  * `authentication/tests.py`

---

### 4. SCRUM-29: Construcción de interfaces gráficas para el listado, creación y edición de Clientes

* **Objetivo:** Crear las pantallas de usuario (HTML/CSS) para el módulo de clientes, priorizando usabilidad, estética moderna y responsividad.
* **Aportes y Solución con IA:**
  * Diseño del listado interactivo (`cliente_list.html`): métricas clave (KPIs), selector de tabs por segmento, tabla de alta legibilidad con acciones por fila y estados vacíos (*empty states*).
  * Formularios estilizados (`cliente_form.html`): selectores visuales por tarjetas (*radio cards*) para segmentación y toggles de activación.
  * Pantalla de detalle (`cliente_detail.html`) y confirmación modal de eliminación (`cliente_confirm_delete.html`).
* **Archivos intervenidos:**
  * `templates/customers/cliente_list.html`
  * `templates/customers/cliente_form.html`
  * `templates/customers/cliente_detail.html`
  * `templates/customers/cliente_confirm_delete.html`

---

### 5. SCRUM-30: Redacción e integración de Pruebas Unitarias (PyUnit) para CRUD y autenticación

* **Objetivo:** Garantizar la cobertura, confiabilidad y calidad del código de modelos, vistas, formularios y control de acceso.
* **Aportes y Solución con IA:**
  * Suites de prueba completas para validación de formato de RUC, unicidad de correo, reglas de segmentación y ciclos de persistencia en `customers/tests.py`.
  * Pruebas de integración de autenticación en `authentication/tests.py`: redirecciones a OIDC para rutas protegidas, validación de herencia de roles y acceso a vistas por rol.
* **Archivos intervenidos:**
  * `customers/tests.py`
  * `authentication/tests.py`
  * `config/settings/test.py`

---

### 6. SCRUM-31: Configuración de documentación automática de código y bitácora IA

* **Objetivo:** Establecer el estándar de documentación del código fuente con Sphinx y la bitácora de interacción con IA (`docs/chat_ia.md`).
* **Aportes y Solución con IA:**
  * Configuración de extensiones autodoc, napoleon y sphinx_rtd_theme en `docs/sphinx/conf.py`.
  * Registro de conversaciones con asistentes en `docs/chat_ia.md`.
* **Archivos intervenidos:**
  * `docs/sphinx/conf.py`
  * `docs/sphinx/index.rst`
  * `docs/chat_ia.md`

---

### 7. SCRUM-41: Estandarización de comandos de ejecución de tests y verificación en README.md

* **Objetivo:** Documentar exhaustivamente los comandos de ejecución de pruebas con Docker Compose y análisis de cobertura (`coverage`), garantizando que la totalidad de pruebas de `authentication` y `customers` pasen sin fallos.
* **Aportes y Solución con IA:**
  * Detección y corrección del desacople de settings en `manage.py`: enrutamiento automático a `config.settings.test` (SQLite in-memory) al invocar `test`, eliminando la necesidad de parámetros largos y evitando conflictos con PostgreSQL.
  * Inclusión formal del paquete `coverage>=7.6.0` en `requirements.txt`.
  * Configuración de exclusiones en `.gitignore` y `.dockerignore` (`.coverage`, `htmlcov/`).
  * Redacción de la sección detallada en `README.md`: guía paso a paso para Docker Compose, comandos para pruebas por módulo/clase/método, auditoría de cobertura por consola y reportes web interactivos en HTML, más instrucciones para entornos locales.
  * Validación integral: 69 tests ejecutados con 100% de éxito y 95% de cobertura global de código.
  * Redacción del documento técnico específico en `docs/documentacion/SCRUM-41_ESTANDARIZACION_TESTS.md`.
* **Archivos intervenidos:**
  * `manage.py`
  * `requirements.txt`
  * `.gitignore`
  * `.dockerignore`
  * `README.md`
  * `docs/documentacion/SCRUM-41_ESTANDARIZACION_TESTS.md`
  * `docs/documentacion/RESOLUCION_TAREAS_IA.md`
  * `docs/chat_ia.md`

---

### 8. SCRUM-42: Actualización de documentos de diseño UML y especificación de pruebas (ERS / DIS_CLA / DIS_CPR)

* **Objetivo:** Actualizar los documentos formales de diseño de clases (`EQUIPO_88_B_DIS_CLA_01`), diagrama de paquetes (`DIS_PAQ_01`), matriz de casos de prueba (`EQUIPO_88_B_DIS_CPR_01`) y requerimientos (`EQUIPO_08_A_ERS_01`) incorporando la entidad `CustomerUserAssignment`, las reglas de cambio de cliente activo y las pruebas del visualizador de documentación.
* **Aportes y Solución con IA:**
  * Modelado formal de `CustomerUserAssignment` en el diseño de clases: atributos completos, restricciones de unicidad `unique_together`, asignación de representante principal único y métodos de ciclo de vida (`activate()`, `deactivate()`, `clean()`).
  * Especificación detallada de la arquitectura de Cliente Activo: diseño de `ActiveCustomerMiddleware`, context processor `active_customer_context` y vista segura `CustomerSwitchActiveView` con validación de pertenencia y respuesta `HTTP 403 Forbidden` ante intentos de suplantación.
  * Diseño del componente `ServeSphinxDocsView` y mapeo de rutas para el visualizador integrado de documentación Sphinx con prevención de Path Traversal.
  * Actualización del diagrama de paquetes en sintaxis Mermaid y detalle de responsabilidades por capa en `DIS_PAQ_01`.
  * Redacción y anexado de la **Matriz Formal de Casos de Prueba (DIS_CPR_01)** compuesta por 18 casos de prueba estructurados (6 para `CustomerUserAssignment`, 6 para reglas de Cliente Activo y 6 para el Visualizador Sphinx).
  * Refinamiento de requerimientos funcionales en `ERS_01` (RF04/RF05, RF-21, nuevo RF-27 y registro de versión ERS v3.1 en el historial de cambios).
* **Archivos intervenidos:**
  * `docs/documentacion/Proyecto/EQUIPO_88_B_DIS_CLA_01_detallado.md`
  * `docs/documentacion/Proyecto/EQUIPO_88_B_DIS_PAQ_01.md`
  * `docs/documentacion/Proyecto/EQUIPO_88_B_DIS_CPR_01_detallado.md`
  * `docs/documentacion/Proyecto/EQUIPO_08_A_ERS_01.md`
  * `docs/documentacion/SCRUM-42_DISENO_UML_Y_CASOS_DE_PRUEBA.md`
  * `docs/documentacion/Jira workflow/TAREAS.md`
  * `docs/chat_ia.md`

---

### 9. SCRUM-43: Documentación de docstrings en código fuente y actualización de Sphinx

* **Objetivo:** Redactar y estandarizar los docstrings estructurados (formato Sphinx/Google style) en las nuevas clases, servicios, context processors y vistas desarrolladas en el Sprint 2, actualizando la bitácora en `docs/chat_ia.md` y compilando el árbol HTML de Sphinx sin advertencias.
* **Aportes y Solución con IA:**
  * Creación de `AuthenticationConfig` con docstrings formales en `authentication/apps.py` e incorporación autodoc para el paquete `authentication`.
  * Normalización de directivas reStructuredText y formato de listas en `customers/services.py` y `customers/urls.py` para prevenir errores de parsing en docutils.
  * Configuración de la extensión `sphinx.ext.viewcode` en `docs/sphinx/source/conf.py` para vincular el código fuente con la documentación generada.
  * Actualización de los archivos `.rst` del árbol de Sphinx (`authentication.rst`, `authentication.templatetags.rst`, `customers.rst`, `modules.rst`, `index.rst`).
  * Validación de compilación limpia de la documentación HTML y actualización de la bitácora IA.
* **Archivos intervenidos:**
  * `authentication/__init__.py`
  * `authentication/apps.py`
  * `authentication/urls.py`
  * `customers/__init__.py`
  * `customers/services.py`
  * `customers/urls.py`
  * `docs/sphinx/source/conf.py`
  * `docs/sphinx/source/index.rst`
  * `docs/sphinx/source/modules.rst`
  * `docs/sphinx/source/authentication.rst`
  * `docs/sphinx/source/authentication.templatetags.rst`
  * `docs/sphinx/source/customers.rst`
  * `docs/chat_ia.md`
  * `docs/documentacion/RESOLUCION_TAREAS_IA.md`

---

### 10. SCRUM-55: Modelo, vistas y formularios para el CRUD de Medios de Pago de Clientes (payments)

* **Objetivo:** Construir la aplicación Django `payments` con el modelo `PaymentMethod`, vistas CBV web protegidas contra IDOR, endpoints API REST (JSON), formularios validados y plantillas dark-mode responsivas para la gestión segura de cuentas bancarias y billeteras de los clientes.
* **Aportes y Solución con IA:**
  * Definición del modelo `PaymentMethod` con clave foránea a `Cliente`, selector de `TipoMedio` (`TRANSFERENCIA`, `BILLETERA`, `TARJETA`, `EFECTIVO`, `OTRO`), datos de entidad bancaria, número de cuenta o teléfono, titular y banderas de predeterminado y activo.
  * Implementación de la exclusividad atómica en `PaymentMethod.save()` para asegurar un único medio de pago predeterminado por cliente sin afectar a otros clientes.
  * Arquitectura de seguridad con resolución de cliente activo (`get_current_cliente`) y filtrado estricto en `get_queryset()` para prevenir vulnerabilidades de Insecure Direct Object References (IDOR), respondiendo `HTTP 404` ante intentos de acceso o manipulación cruzada.
  * Desarrollo de CBVs (`PaymentMethodListView`, `PaymentMethodCreateView`, `PaymentMethodUpdateView`, `PaymentMethodDeleteView`, `PaymentMethodSetDefaultView`, `PaymentMethodToggleActiveView`) y endpoints REST (`PaymentMethodListCreateAPIView`, `PaymentMethodDetailAPIView`).
  * Diseño de interfaces con KPIs en tarjetas, filtros de búsqueda, selector de predeterminado y estados vacíos (*empty states*).
  * Elaboración de 21 tests automatizados que elevan la suite completa a 96 tests aprobados y alta cobertura.
* **Archivos intervenidos:**
  * `payments/models.py`
  * `payments/forms.py`
  * `payments/views.py`
  * `payments/urls.py`
  * `payments/admin.py`
  * `payments/apps.py`
  * `payments/tests.py`
  * `payments/migrations/0001_initial.py`
  * `templates/payments/paymentmethod_list.html`
  * `templates/payments/paymentmethod_form.html`
  * `templates/payments/paymentmethod_confirm_delete.html`
  * `config/settings/base.py`
  * `config/urls.py`
  * `templates/base.html`
  * `docs/documentacion/SCRUM-55_CRUD_MEDIOS_DE_PAGO.md`
  * `docs/documentacion/Jira workflow/TAREAS.md`
  * `docs/chat_ia.md`

---

### 11. SCRUM-50: Modelos de Datos para Monedas, Tasas de Cambio y Comisiones (rates)

* **Objetivo:** Crear la aplicación Django `rates` y definir las entidades del motor financiero transaccional: catálogo de divisas (`Currency`), cotizaciones con cálculo automático de spread (`ExchangeRate`) y reglas tarifarias/bonificaciones por segmento de cliente (`SegmentCommission`), con administración Django y pruebas unitarias con cobertura del 100%.
* **Aportes y Solución con IA:**
  * Creación y registro de la aplicación `rates` en `config/settings/base.py`.
  * Definición del modelo `Currency` con validación estricta de códigos ISO 4217 de 3 caracteres alfabéticos, normalización en mayúsculas, símbolo y precisión decimal.
  * Definición del modelo `ExchangeRate` con claves foráneas protegidas (`models.PROTECT`), validaciones financieras de consistencia (`sell_rate >= buy_rate`, tasas positivas, pares distintos, coherencia de vigencia) y cálculo automático de `spread = sell_rate - buy_rate` al persistir.
  * Definición del modelo `SegmentCommission` vinculado a las opciones de `Cliente.Segmentacion` con campos de porcentaje (0 a 100%), cargo fijo, descuento sobre el spread y métodos auxiliares `calculate_commission()` y `apply_spread_discount()`.
  * Configuración del panel de administración Django (`rates/admin.py`) con filtros, búsquedas, jerarquía de fechas y asignación automática de usuario operador en `save_model()`.
  * Desarrollo de 21 pruebas unitarias completas en `rates/tests.py`, elevando la suite general del proyecto a 117 tests con 100% de éxito y 100% de cobertura en el nuevo módulo.
* **Archivos intervenidos:**
  * `rates/__init__.py`
  * `rates/apps.py`
  * `rates/models.py`
  * `rates/admin.py`
  * `rates/tests.py`
  * `rates/migrations/0001_initial.py`
  * `config/settings/base.py`
  * `docs/documentacion/SCRUM-50_MODELOS_RATES.md`
  * `docs/documentacion/RESOLUCION_TAREAS_IA.md`
  * `docs/documentacion/Jira workflow/TAREAS.md`
  * `docs/chat_ia.md`

---

### 12. SCRUM-53: Parametrización de Comisiones por Segmento y Motor de Cálculo de Tasas Netas

* **Objetivo:** Desarrollar la lógica de negocio, motor financiero transaccional, vistas administrativas CBVs, simulador de cotizaciones y endpoints API REST JSON para configurar las reglas de comisión por segmento de cliente (Minorista, Mayorista, Corporativo, VIP) e integrar el calculador de tasas netas aplicables según el cliente activo.
* **Aportes y Solución con IA:**
  * Implementación de `RateCalculationService` en `rates/services.py` para resolución dinámica de cliente activo, obtención de reglas tarifarias por segmento y liquidación matemática de cotizaciones (bonificación sobre el spread, comisiones porcentuales y fijas, importes brutos y netos finales).
  * Desarrollo de formularios `SegmentCommissionForm`, `SegmentCommissionFilterForm` y `RateCalculatorForm` con validaciones de límites en `rates/forms.py`.
  * Creación de controladores CBVs para CRUD de comisiones (`SegmentCommissionListView`, `CreateView`, `UpdateView`, `DeleteView`, `DetailView`) y cotizador interactivo (`RateCalculatorView`) en `rates/views.py`.
  * Implementación de endpoints API REST JSON: `CalculateNetRateApiView` (`/rates/api/calculate/`), `SegmentCommissionListApiView` y `SegmentCommissionDetailApiView`.
  * Diseño de plantillas HTML responsivas con estética corporativa y alertas contextuales en `templates/rates/` y actualización del menú en `templates/base.html`.
  * Creación de 71 pruebas unitarias en `rates/tests.py` alcanzando un **97% de cobertura de código** en `rates` y elevando la suite general del proyecto a **167 tests exitosos (100% OK)**.
* **Archivos intervenidos:**
  * `rates/services.py`
  * `rates/forms.py`
  * `rates/views.py`
  * `rates/urls.py`
  * `rates/models.py`
  * `rates/tests.py`
  * `config/urls.py`
  * `templates/rates/commission_list.html`
  * `templates/rates/commission_form.html`
  * `templates/rates/commission_detail.html`
  * `templates/rates/commission_confirm_delete.html`
  * `templates/rates/rate_calculator.html`
  * `templates/base.html`
  * `docs/documentacion/Proyecto/SCRUM-53.md`
  * `docs/documentacion/RESOLUCION_TAREAS_IA.md`
  * `docs/documentacion/Jira workflow/TAREAS.md`
  * `docs/chat_ia.md`

---

### 13. SCRUM-56: Suite de Pruebas Unitarias e Integración para los módulos de negocio

* **Objetivo:** Consolidar la validación automatizada de los módulos de monedas, cotizaciones, comisiones, medios de pago, clientes y autenticación de usuarios mediante pruebas unitarias e integración con Django `TestCase`.
* **Aportes y Solución con IA:**
  * Verificación de creación, normalización y validación de monedas; cálculo automático de spread; y reglas de comisión segmentadas, incluyendo descuentos sobre el spread.
  * Cobertura de los flujos CRUD web y API de clientes y medios de pago, con validación de aislamiento por cliente y de medio predeterminado.
  * Pruebas de autenticación, vinculación de usuarios OIDC/Keycloak y cierre de sesión, comprobando la invalidación de la sesión local y la redirección SSO.
  * Se corrigió la selección de cotizaciones para que el cotizador descarte tasas expiradas y tasas cuya vigencia aún no inició. Las pruebas de integración verifican que el endpoint de cálculo responda `404` si no hay una cotización vigente.
  * Ejecución integral de la suite: **182 pruebas aprobadas**.
* **Archivos intervenidos:**
  * `rates/services.py`
  * `rates/tests.py`
  * `authentication/tests.py`
  * `docs/documentacion/RESOLUCION_TAREAS_IA.md`

---

### 14. SCRUM-92: Modelado de pasarela y servicio de webhook de Stripe en apps/payments/

* **Objetivo:** Implementar en `payments/` el modelo de pasarela externa, el servicio de integración `StripeService` (sesiones de Checkout y PaymentIntent) y el endpoint receptor de webhooks (`stripe_webhook`) con validación criptográfica y procesamiento idempotente.
* **Aportes y Solución con IA:**
  * Modelado de datos en `payments/models.py`:
    * `PaymentGatewayRecord`: seguimiento de órdenes y sesiones de Stripe Checkout / PaymentIntents con estados (`PENDIENTE`, `COMPLETADO`, `FALLIDO`, `CANCELADO`, `REEMBOLSADO`), montos, divisas y URLs de redirección.
    * `PaymentWebhookEvent`: registro inmutable con `event_id` único para garantizar idempotencia y prevenir dobles acreditaciones ante reintentos de Stripe.
  * Servicio `StripeService` en `payments/services.py`:
    * Conversión bidireccional y normalización de montos para divisas estándar (en centavos) y divisas de cero decimales como el guaraní paraguayo (`PYG`).
    * Creación de sesiones de Stripe Checkout (`create_checkout_session`) y PaymentIntents (`create_payment_intent`).
    * Verificación de firmas criptográficas HMAC-SHA256 (`verify_webhook_signature`) mediante `stripe.Webhook.construct_event`.
    * Procesador de eventos (`process_webhook_event`) con soporte para `checkout.session.completed`, `payment_intent.succeeded`, `payment_intent.payment_failed` y `checkout.session.expired`, actualizando transitoriamente el estado de la transacción a `COMPLETADA`.
  * Controlador y enrutamiento en `payments/views.py` y `payments/urls.py`:
    * Endpoint `@csrf_exempt` `stripe_webhook` (`/payments/webhook/stripe/`) con validación de cabecera `Stripe-Signature`.
    * Vista CBV `StripeCreateCheckoutSessionView` (`/payments/stripe/checkout/<int:transaction_id>/`) con validación de cliente activo y control de acceso.
  * Configuración de entorno en `config/settings/base.py` y `.env.example` (`STRIPE_PUBLIC_KEY`, `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, `STRIPE_CURRENCY`).
  * Migración `payments/migrations/0007_paymentwebhookevent_paymentgatewayrecord.py`.
  * Registro en panel de administración `payments/admin.py` e indexación en Sphinx `docs/sphinx/source/payments.rst`.
  * Suite de pruebas automatizadas: 24 tests unitarios y de integración en `payments/tests.py` con mocks de la API de Stripe, elevando el total a **313 tests aprobados con 100% de éxito (OK)**.
* **Archivos intervenidos:**
  * `payments/models.py`
  * `payments/services.py`
  * `payments/views.py`
  * `payments/urls.py`
  * `payments/admin.py`
  * `payments/tests.py`
  * `payments/migrations/0007_paymentwebhookevent_paymentgatewayrecord.py`
  * `config/settings/base.py`
  * `.env.example`
  * `requirements.txt`
  * `docs/sphinx/source/payments.rst`
  * `docs/chat_ia.md`
  * `docs/documentacion/Jira workflow/TAREAS.md`
  * `docs/documentacion/Proyecto/RESOLUCION_TAREAS_IA.md`

---

### 14. SCRUM-93: Servicio de simulación y confirmación bancaria local SIPAP

* **Objetivo:** Implementar en `payments/` el servicio de conciliación interbancaria SIPAP (`SipapService`), modelado del comprobante bancario (`SipapTransferRecord`), validación de códigos de transferencia, cuentas de origen/destino y endpoints de confirmación automática de depósitos con estricta idempotencia y transición a `CANCELADA` ante rechazos (criterio SCRUM-87).
* **Aportes y Solución con IA:**
  * Modelado de datos en `payments/models.py`:
    * `SipapTransferRecord`: entidad representativa de la transferencia interbancaria nacional con campos: `codigo_transferencia` (único, ej. `SIPAP-YYYYMMDD-XXXXXX`), `transaction` (FK opcional a `Transaction`), `gateway_record` (FK a `PaymentGatewayRecord`), `banco_origen`, `cuenta_origen`, `titular_origen`, `documento_origen`, `banco_destino`, `cuenta_destino`, `monto`, `moneda`, `estado` (`PENDIENTE`, `CONFIRMADA`, `RECHAZADA`, `REVERTIDA`), `motivo_rechazo`, `fecha_transferencia`, `fecha_conciliacion`, `metadata` y timestamps.
  * Servicio `SipapService` en `payments/services.py`:
    * `generate_transfer_code(prefix='SIPAP')`: generador de códigos estándar correlativos.
    * `simulate_transfer(...)`: inyección de transferencias simuladas para entornos operativos y de prueba con soporte de confirmación inmediata opcional.
    * `validate_transfer(...)`: validación de existencia, montos exactos, divisas y cuentas remitentes.
    * `confirm_deposit(...)`: conciliación atómica y automática de depósitos bancarios. Aplica control de **idempotencia estricta** verificando comprobantes ya conciliados para evitar duplicación de asientos, actualiza `PaymentGatewayRecord` a `COMPLETADO` y transiciona la transacción cambiaria vinculada de `PENDIENTE` a `COMPLETADA`.
    * `reject_transfer(...)`: registro de rechazos por disconformidad bancaria, actualizando la pasarela a `FALLIDO` y cancelando atómicamente la orden cambiaria vinculada (`CANCELADA`).
  * Vistas y Enrutamiento en `payments/views.py` y `payments/urls.py`:
    * `sipap_confirm_deposit` (`/payments/sipap/confirmar/`): endpoint POST `@csrf_exempt` para conciliación automática e idempotente.
    * `sipap_simulate_transfer` (`/payments/sipap/simular/`): endpoint POST `@csrf_exempt` para generación controlada de comprobantes simulados.
    * `sipap_query_status` (`/payments/sipap/consultar/<str:codigo>/`): endpoint GET para consulta de estado de transferencias.
    * `sipap_reject_transfer` (`/payments/sipap/rechazar/`): endpoint POST `@csrf_exempt` para rechazo documentado y anulación de órdenes.
  * Migración generada: `payments/migrations/0008_sipaptransferrecord.py`.
  * Registro en Django Admin: `payments/admin.py` con `SipapTransferRecordAdmin`.
  * Suite de pruebas automatizadas: pruebas unitarias exhaustivas (`SipapServiceTestCase`) y de integración HTTP (`SipapEndpointsTestCase`) en `payments/tests.py`, elevando la cobertura a **330 tests aprobados al 100% (OK)**.
* **Archivos intervenidos:**
  * `payments/models.py`
  * `payments/services.py`
  * `payments/views.py`
  * `payments/urls.py`
  * `payments/admin.py`
  * `payments/tests.py`
  * `payments/migrations/0008_sipaptransferrecord.py`
  * `docs/documentacion/Jira workflow/TAREAS.md`
  * `docs/documentacion/Proyecto/RESOLUCION_TAREAS_IA.md`
  * `docs/chat_ia.md`

---

### 15. SCRUM-94: Orquestación en TransactionService para transición atómica de pago y liquidación

* **Objetivo:** Extender `apps/transactions/services.py` y `apps/transactions/models.py` para procesar la confirmación y liquidación atómica de pagos entrantes (Stripe o SIPAP), verificar rigurosamente la integridad de montos y divisas, y transicionar de forma atómica e idempotente el estado de la transacción de `PENDIENTE` a `COMPLETADA` registrando `fecha_pago`, `referencia_externa_pago` y `pasarela_pago` (criterio SCRUM-87).
* **Aportes y Solución con IA:**
  * Extensión del Modelo `Transaction` (`transactions/models.py`):
    * Incorporación de campos de liquidación: `fecha_pago` (timestamp de confirmación), `referencia_externa_pago` (identificador devuelto por Stripe o comprobante SIPAP) y `pasarela_pago` (STRIPE, SIPAP, EFECTIVO).
    * Actualización del método `mark_as_completed` para persistir atómicamente `fecha_pago`, `referencia_externa_pago`, `pasarela_pago` y `observaciones`.
  * Orquestación Transaccional en `TransactionService` (`transactions/services.py`):
    * `process_payment_confirmation`: método maestro de liquidación con validaciones exhaustivas:
      * Control estricto de **idempotencia**: ante reintentos o llamadas repetidas con la misma referencia, retorna la orden completada sin duplicar operaciones contables. Si ya fue liquidada con una referencia distinta, rechaza la operación.
      * Verificación de estado previo: bloquea liquidaciones sobre órdenes canceladas o terminales.
      * Validación de monto exacto: compara el monto recibido con el `monto_origen` de la orden, arrojando `ValidationError` ante cualquier discrepancia.
      * Validación de divisa: compara la divisa informada con la `moneda_origen` esperada (ej. PYG vs USD).
      * Transición atómica: actualiza el estado de la orden a `COMPLETADA`, asienta la auditoría en observaciones y sincroniza registros vinculados de `PaymentGatewayRecord`.
    * Métodos de conveniencia: `confirm_stripe_payment`, `confirm_sipap_payment` y `reject_payment_and_cancel`.
  * Integración con `payments/services.py`:
    * Delegación completa desde `StripeService._mark_transaction_completed` hacia `TransactionService.confirm_stripe_payment`.
    * Delegación desde `SipapService.confirm_deposit` hacia `TransactionService.confirm_sipap_payment`.
    * Delegación desde `SipapService.reject_transfer` hacia `TransactionService.reject_payment_and_cancel`.
  * Panel Administrativo y Migración:
    * Actualización de `TransactionAdmin` en `transactions/admin.py` con filtros y visualización de pasarela, fecha de pago y referencia.
    * Migración `transactions/migrations/0002_transaction_fecha_pago_transaction_pasarela_pago_and_more.py`.
  * Suite de Pruebas Automatizadas:
    * Se incorporó `TransactionPaymentOrchestrationTest` en `transactions/tests.py` con 9 pruebas unitarias que cubren: liquidación exitosa, discrepancia de monto, discrepancia de moneda, idempotencia estricta, rechazo sobre órdenes canceladas, métodos helper y rechazos de pasarela, alcanzando un total de **339 tests aprobados al 100% (OK)**.
* **Archivos intervenidos:**
  * `transactions/models.py`
  * `transactions/services.py`
  * `transactions/admin.py`
  * `transactions/tests.py`
  * `transactions/migrations/0002_transaction_fecha_pago_transaction_pasarela_pago_and_more.py`
  * `payments/services.py`
  * `docs/documentacion/Jira workflow/TAREAS.md`
  * `docs/documentacion/Proyecto/RESOLUCION_TAREAS_IA.md`
  * `docs/chat_ia.md`

---

### 16. SCRUM-95: Vistas e interfaces de usuario para pago en línea y confirmación bancaria

* **Objetivo:** Construir la interfaz de usuario y las vistas web para el flujo de pago del cliente (`templates/transactions/payment_checkout.html`), permitiendo la selección entre pasarela de tarjetas internacional (Stripe Checkout) y transferencia bancaria local (SIPAP), con integración al temporizador de cotización congelada y modales interactivos para carga de comprobantes y simulación asistida.
* **Aportes y Solución con IA:**
  * Vista Web de Checkout (`TransactionPaymentCheckoutView` en `transactions/views.py`):
    * Vista basada en clases (`DetailView`, `LoginRequiredMixin`) protegida contra IDOR asegurando que únicamente el cliente titular autenticado o personal administrativo pueda acceder al checkout.
    * Comprobaciones de seguridad en el ciclo de vida:
      * Si la orden ya está `COMPLETADA`, redirige al detalle con mensaje informativo.
      * Si la orden está `CANCELADA`, redirige al detalle con mensaje de advertencia.
      * Si la cotización congelada ha expirado (>5 minutos), cancela automáticamente la transacción y redirige al detalle.
    * Procesamiento de confirmación de comprobante SIPAP (`POST` estándar y `POST AJAX`):
      * Valida el ingreso de `codigo_transferencia`, banco emisor y datos del remitente.
      * Invoca a `TransactionService.confirm_sipap_payment` para conciliar atómicamente la orden y transicionarla a `COMPLETADA`.
      * Soporta la acción `simulate_sipap` para generar transferencias asistidas en entornos de demostración y QA.
  * Plantilla Interactiva de Checkout (`templates/transactions/payment_checkout.html`):
    * Diseño responsivo adaptado al sistema de diseño oscuro de Global Exchange.
    * Resumen financiero de la orden: Monto a pagar destacado, desglose de cotización, comisiones aplicadas, monto neto a recibir y medio de acreditación destino.
    * Temporizador regresivo en JavaScript de 5 minutos sincronizado con el timestamp de creación de la transacción.
    * Sección de Pasarela Stripe: Formulario con redirección segura a Stripe Checkout (`payments:stripe-create-checkout`) con insignias de seguridad PCI-DSS y cifrado SSL.
    * Sección de Cuenta Recaudadora SIPAP: Exhibición de datos bancarios institucionales de Global Exchange (Banco, RUC, N° de Cuenta, Titular y Concepto requerido con botón para copiar al portapapeles).
    * Modales interactivos: Modal de carga manual de comprobante SIPAP y modal de simulación asistida de transferencias.
  * Enrutamiento y Enlaces de Navegación:
    * Rutas registradas en `transactions/urls.py`: `path('<int:pk>/pago/', ...)` y alias `path('<int:pk>/checkout/', ...)`.
    * En `templates/transactions/transaction_detail.html`: Se integró el botón y banner "Pagar Ahora / Proceder al Checkout" cuando la orden está pendiente, y el bloque de detalles de pasarela y referencia externa cuando la orden está liquidada.
  * Suite de Pruebas Automatizadas:
    * Se incorporó `TransactionPaymentCheckoutViewTest` en `transactions/tests.py` con 13 pruebas unitarias exhaustivas que cubren: acceso autenticado exitoso, redirección de usuarios no autenticados, protección IDOR multi-inquilino, bloqueo y redirección en estados terminales, cancelación automática por cotización expirada, conciliación SIPAP vía POST tradicional y AJAX, simulación asistida, y renderizado condicional de botones y pasarelas en el detalle.
    * Total acumulado del proyecto: **352 tests unitarios aprobados al 100% (OK)**.
* **Archivos intervenidos:**
  * `transactions/views.py`
  * `transactions/urls.py`
  * `templates/transactions/payment_checkout.html`
  * `templates/transactions/transaction_detail.html`
  * `transactions/tests.py`
  * `docs/documentacion/Jira workflow/TAREAS.md`
  * `docs/documentacion/Proyecto/RESOLUCION_TAREAS_IA.md`
  * `docs/chat_ia.md`

---

### 17. SCRUM-104: Suite de Pruebas Unitarias automatizadas para Pagos, MFA, Notificaciones y RBAC

* **Objetivo:** Escribir la suite completa de tests en PyUnit (`apps/payments/tests/`, `apps/transactions/tests/`, `apps/rates/tests/`, `apps/authentication/tests/`) con mocks de webhooks de Stripe/SIPAP, validación de señales de alertas y verificación de permisos HTTP 403.
* **Aportes y Solución con IA:**
  * **Pasarela de Pagos y Webhooks (`payments/tests.py`):**
    * Mocks de webhooks de Stripe (`checkout.session.completed`), validación de firmas criptográficas inválidas (retorno 400), y control de idempotencia con el modelo `PaymentWebhookEvent`.
    * Cobertura completa de simulación, conciliación de depósitos y rechazo bancario de transferencias locales en `SipapService`.
    * Pruebas del modelo `PaymentGatewayRecord` cubriendo estados de auditoría y transiciones.
  * **Notificaciones y Señales de Cotización (`rates/tests.py`):**
    * Verificación de la señal `post_save` de `ExchangeRate` para la evaluación y activación de `ExchangeAlert`.
    * Cobertura de condiciones de umbral (`MAYOR_IGUAL`, `MENOR_IGUAL`), invocación a `NotificationService`, y casos límite (alertas inactivas, sin usuarios asignados).
  * **Control de Acceso y RBAC HTTP 403 / Redirección (`authentication/tests.py`):**
    * Verificación de permisos y aislamiento de roles en vistas administrativas (retorno HTTP 403 o redirección según política de seguridad).
    * Validación de redirección de usuarios no autenticados (`/oidc/authenticate/`).
  * **Aislamiento IDOR y Recibos (`transactions/tests.py`):**
    * Verificación contra IDOR en vistas de detalle, cancelación y comprobantes de liquidación cambiaria.
    * Cobertura de la vista de recibos (`TransactionReceiptView`).
  * **Compatibilidad de Rutas `apps.*` (`apps/__init__.py`):**
    * Enrutamiento dinámico en `sys.modules` para permitir ejecuciones bajo la nomenclatura `apps.<modulo>.tests`.
  * **Resultados:** 455 tests totales en la suite pasando al 100% (OK) con 0 fallos y 0 errores.
* **Archivos intervenidos:**
  * `apps/__init__.py`
  * `authentication/tests.py`
  * `payments/tests.py`
  * `rates/tests.py`
  * `transactions/tests.py`
  * `docs/documentacion/SCRUM-104.md`
  * `docs/documentacion/Proyecto/RESOLUCION_TAREAS_IA.md`
  * `docs/chat_ia.md`

---

### 18. SCRUM-105: Actualización de Documentación de Diseño UML (Clases, Paquetes, Casos de Prueba) y ERS v3.4

* **Objetivo:** Actualizar los documentos formales de ingeniería: diagrama de clases (`DIS_CLA_01`), diagrama de paquetes (`DIS_PAQ_01`), casos de prueba (`DIS_CPR_01`) y especificación ERS incorporando los módulos de pasarelas de pago, MFA, alertas y RBAC.
* **Aportes y Solución con IA:**
  * **Especificación de Requerimientos de Software (ERS v3.4 - `EQUIPO_08_A_ERS.md`):**
    * Incorporación de definiciones formales de Stripe, SIPAP (BCP), MFA/TOTP, Webhooks e Idempotencia.
    * Formalización de Requerimientos Funcionales RF-39 (Stripe Checkout y Webhooks), RF-40 (Conciliación Bancaria Local SIPAP), RF-41 (Orquestación Transaccional y Liquidación Atómica), RF-42 (Vistas de Checkout y Pago en Línea), RF-43 (Autenticación Multifactor MFA), RF-44 (Alertas de Cotización y Centro de Notificaciones) y RF-45 (Módulo de Permisos RBAC y Menú Dinámico).
    * Incorporación de Requerimientos No Funcionales RNF-SEC-05 (Firma criptográfica en webhooks), RNF-SEC-06 (Idempotencia estricta en pagos) y RNF-SEC-07 (Principio de menor privilegio y bloqueo HTTP 403).
    * Registro formal en el historial de cambios (versión 3.4 fechada al 12/10/2026).
  * **Diagrama de Clases UML (`DIS_CLA_01` - `EQUIPO_88_B_DIS_CLA_01.md`):**
    * Documentación detallada de atributos, métodos y multiplicidades para `PaymentWebhookEvent`, `PaymentGatewayRecord`, `SipapTransferRecord`, `StripeService`, `SipapService`, `ExchangeAlert`, `NotificationService`, decoradores RBAC y claims MFA.
    * Actualización del modelo `Transaction` con campos de pago (`fecha_pago`, `referencia_externa_pago`, `pasarela_pago`).
    * Diagrama Mermaid integral actualizado reflejando todas las entidades de dominio y servicios del Sprint 4.
  * **Diagrama de Paquetes y Arquitectura (`DIS_PAQ_01` - `EQUIPO_88_B_DIS_PAQ_01.md`):**
    * Actualización de responsabilidades y componentes de `apps.payments`, `apps.transactions`, `apps.rates` y `apps.authentication`.
    * Ampliación del catálogo de interfaces expuestas (endpoints webhook, conciliación/simulación SIPAP, checkout interactivo, alertas de cambio y perfil MFA).
  * **Casos de Prueba Formales (`DIS_CPR_01` - `EQUIPO_88_B_DIS_CPR_01.md`):**
    * Incorporación de 31 nuevos casos de prueba estructurados: Módulo 16 CPR-STR (Stripe y Webhooks), Módulo 17 CPR-SIP (SIPAP), Módulo 18 CPR-ALT (Alertas y Notificaciones), Módulo 19 CPR-RBC (RBAC y MFA) y Módulo 20 CPR-ORQ (Orquestación atómica de pagos).
  * **Documento Específico de Tarea:**
    * Creación de `docs/documentacion/SCRUM-105.md` con trazabilidad completa de los artefactos intervenidos.
* **Archivos intervenidos:**
  * `docs/documentacion/Proyecto/EQUIPO_08_A_ERS.md`
  * `docs/documentacion/Proyecto/EQUIPO_88_B_DIS_CLA_01.md`
  * `docs/documentacion/Proyecto/EQUIPO_88_B_DIS_PAQ_01.md`
  * `docs/documentacion/Proyecto/EQUIPO_88_B_DIS_CPR_01.md`
  * `docs/documentacion/SCRUM-105.md`
  * `docs/documentacion/Proyecto/RESOLUCION_TAREAS_IA.md`
  * `docs/chat_ia.md`

---

### 19. SCRUM-106: Generación de docstrings Sphinx, actualización de docs/chat_ia.md y etiquetado Git Tag v4.0.0-sprint4

* **Objetivo:** Redactar y normalizar docstrings Sphinx en todos los nuevos módulos, recompilar el sitio de documentación Sphinx HTML sin advertencias, registrar las conversaciones de IA en `docs/chat_ia.md` y crear el Git Tag oficial `v4.0.0-sprint4` para la entrega del Hito 6 / Cierre de Sprint 4.
* **Aportes y Solución con IA:**
  * **Estandarización y Depuración de Docstrings Sphinx (reStructuredText):**
    * Normalización estricta de docstrings en `authentication/permissions.py` eliminando errores de indentación inesperada e insertando líneas en blanco previas a listas de elementos.
    * Corrección de directivas y referencias en `authentication/tests.py`, `payments/models.py`, `payments/services.py`, `transactions/services.py` y `transactions/views.py`.
    * Encapsulado en formato código (`` ````) de tokens y prefijos con guión bajo (`cs_test_...`, `pi_...`, `sk_test_...`, `whsec_...`) para neutralizar advertencias de enlaces rotos o targets desconocidos de docutils.
  * **Actualización del Catálogo Sphinx (`docs/sphinx/`):**
    * Creación del directorio de recursos estáticos `docs/sphinx/source/_static`.
    * Vinculación del módulo de señales `rates.signals` en `docs/sphinx/source/rates.rst`.
    * Vinculación del módulo de permisos y mixins RBAC `authentication.permissions` en `docs/sphinx/source/authentication.rst`.
  * **Compilación HTML de Documentación:**
    * Compilación exitosa en modo estricto (`sphinx-build -W -b html`) obteniendo **0 advertencias y 0 errores** (`build succeeded`), con el sitio completo generado en `docs/sphinx/build/html/`.
  * **Bitácora de IA y Documentación Técnica:**
    * Registro de actividades en `docs/chat_ia.md`.
    * Elaboración del documento detallado `docs/documentacion/SCRUM-106.md`.
  * **Etiquetado Oficial Git:**
    * Creación del tag anotado `v4.0.0-sprint4`.
  * **Verificación de Pruebas Unitarias:**
    * Ejecución completa de la suite del sistema: **455 tests aprobados al 100% de éxito (OK)**, 0 fallos, 0 errores, sin regresiones.
* **Archivos intervenidos:**
  * `authentication/permissions.py`
  * `authentication/tests.py`
  * `payments/models.py`
  * `payments/services.py`
  * `transactions/services.py`
  * `transactions/views.py`
  * `docs/sphinx/source/rates.rst`
  * `docs/sphinx/source/authentication.rst`
  * `docs/sphinx/source/_static/`
  * `docs/documentacion/SCRUM-106.md`
  * `docs/documentacion/Proyecto/RESOLUCION_TAREAS_IA.md`
  * `docs/chat_ia.md`




---

### 20. SCRUM-121: Vistas y endpoints para consulta, visualización y descarga de KUDE PDF y XML firmado / Terminal Táctil Kiosco de Autoservicio

* **Objetivo:** Desarrollar en pps/transactions/ o pps/kiosk/ la vista táctil simplificada /kiosk/ con layout dark-mode de alta legibilidad, selección rápida de divisas, cotizador en tiempo real, validación express de cliente por RUC/Cédula y temporizador de seguridad por inactividad, junto con el sistema de consulta, visualización y descarga de facturación electrónica KuDE en PDF y XML firmado.
* **Aportes y Solución con IA:**
  * **Terminal Táctil Kiosco de Autoservicio (/kiosk/):**
    * Diseño de interfaz responsiva en modo oscuro (	emplates/kiosk/kiosk_home.html) de alto contraste con tarjetas interactivas de monedas.
    * Teclado virtual táctil (Keypad) en pantalla con presets de montos rápidos.
    * Temporizador de seguridad de 90 segundos con detección de toques/eventos, alerta modal de inactividad a los 15s y reseteo automático al estado inicial.
    * Endpoints REST JSON: cotización en tiempo real (/kiosk/api/quote/), validación express de cliente (/kiosk/api/customer/lookup/), registro de clientes en 1 toque (/kiosk/api/customer/register/) y formalización instantánea de operaciones (/kiosk/api/transact/).
  * **Facturación Electrónica KuDE (SIFEN / e-Kuatia):**
    * Modelo ElectronicInvoice vinculado a Transaction para gestión fiscal, CDC de 44 dígitos, timbrado y número de factura.
    * Implementación del algoritmo oficial Módulo 11 de la DNIT (compute_mod11_dv) para generación del CDC de 44 dígitos.
    * Generador de XML firmado conforme a especificaciones e-Kuatia y firma digital XMLDSig.
    * Generador binario nativo en Python de comprobantes KuDE PDF-1.4 (KudePdfGenerator) con sellos, CDC formateado, tabla de liquidación y código QR de SIFEN.
    * Vistas y endpoints para visualización HTML (/transactions/<pk>/kude/), descarga de PDF (/transactions/<pk>/kude/pdf/), descarga de XML firmado (/transactions/<pk>/kude/xml/) y API pública de consulta (/kude/<identifier>/).
  * **Verificación y Calidad:**
    * Suite automatizada de 20 tests unitarios e integración en 	ransactions/tests_kiosk_kude.py.
    * Suite completa del proyecto: **475 tests exitosos al 100% (OK)**, 0 regresiones.
    * Compilación limpia de Sphinx con 0 advertencias (sphinx-build -W -b html).
* **Archivos intervenidos:**
  * 	ransactions/models.py
  * 	ransactions/migrations/0003_electronicinvoice.py
  * 	ransactions/kude_service.py
  * 	ransactions/kude_pdf.py
  * 	ransactions/kude_views.py
  * 	ransactions/kiosk_views.py
  * 	ransactions/kiosk_urls.py
  * 	ransactions/urls.py
  * config/urls.py
  * pps/__init__.py
  * 	emplates/kiosk/kiosk_home.html
  * 	emplates/transactions/kude.html
  * 	emplates/transactions/receipt.html
  * 	emplates/transactions/transaction_detail.html
  * 	emplates/base.html
  * 	ransactions/tests_kiosk_kude.py
  * 	ransactions/tests.py
  * docs/documentacion/SCRUM-121.md
  * docs/documentacion/Proyecto/RESOLUCION_TAREAS_IA.md
  * docs/chat_ia.md


---

### 21. SCRUM-122: Protocolo de cuota y cliente real FacturaSeguraClient con reserva blindada de 10 pruebas / KioskCashService

* **Objetivo:** Implementar el servicio `KioskCashService` que simula la aceptación física de billetes y dispensación de divisas en la terminal, validando denominaciones permitidas, disponibilidad de saldo en la caja del tótem y generando el comprobante con código QR, junto con el protocolo de cuota y cliente real `FacturaSeguraClient` con reserva blindada de 10 pruebas.
* **Aportes y Solución con IA:**
  * **Protocolo de Cuota y Cliente Real `FacturaSeguraClient`:**
    * Modelo `FacturaSeguraConfig` para parametrización del PAC, cuota total, consumida y reserva blindada (`test_quota_reserved = 10`).
    * Implementación de la reserva blindada de 10 pruebas: si la cuota comercial se agota, las llamadas ordinarias son bloqueadas (`QuotaShieldExhaustedError`), garantizando que la ejecución de tests y QA nunca se interrumpa.
    * Métodos de emisión (`emitir_factura`), consulta de estado (`consultar_factura`), balance de cuota (`consultar_cuota`) y anulación (`cancelar_factura`).
  * **Servicio de Efectivo en Terminales Kiosco (`KioskCashService`):**
    * Modelos de hardware `KioskTotem`, casetes de billetes `KioskCashVault` y comprobantes `KioskCashOperation`.
    * Catálogo de denominaciones de curso legal permitidas para PYG, USD, EUR, BRL y ARS, con rechazo de billetes inválidos (`InvalidBillDenominationError`).
    * Aceptación física de billetes con control de capacidad en casetes receptores.
    * Algoritmo de dispensación física de divisas (Bounded Coin Change voraz con backtracking) que minimiza la cantidad de piezas físicas y valida disponibilidad de saldo (`InsufficientTotemBalanceError`, `CannotDispenseExactChangeError`).
    * Generador nativo puro de código QR en SVG y sellos de seguridad SHA-256.
  * **Endpoints, Vistas y Plantillas:**
    * Endpoints REST para estado de caja (`/kiosk/api/cash/status/`), aceptación (`/kiosk/api/cash/accept/`), dispensación (`/kiosk/api/cash/dispense/`) y comprobantes (`/kiosk/api/cash/receipt/<uuid>/`).
    * Vista imprimible de ticket térmico con código QR en `templates/kiosk/cash_receipt.html`.
    * Integración fluida en `/kiosk/api/transact/` y plantilla `templates/kiosk/kiosk_home.html`.
  * **Verificación y Calidad:**
    * Suite automatizada de 25 tests unitarios e integración en `transactions/tests_kiosk_cash_facturasegura.py`.
    * Suite completa del proyecto: **500 tests exitosos al 100% (OK)**, 0 regresiones.
    * Compilación limpia de Sphinx con 0 advertencias (`sphinx-build -W -b html`).
* **Archivos intervenidos:**
  * `transactions/models.py`
  * `transactions/migrations/0004_facturaseguraconfig_kiosktotem_kioskcashoperation_and_more.py`
  * `transactions/facturasegura_client.py`
  * `transactions/kiosk_cash_service.py`
  * `transactions/kiosk_views.py`
  * `transactions/kiosk_urls.py`
  * `templates/kiosk/cash_receipt.html`
  * `templates/kiosk/kiosk_home.html`
  * `transactions/tests_kiosk_cash_facturasegura.py`
  * `transactions/tests.py`
  * `docs/documentacion/SCRUM-122.md`
  * `docs/documentacion/Proyecto/RESOLUCION_TAREAS_IA.md`
  * `docs/chat_ia.md`

---

### 22. SCRUM-114: Modelado de datos para Cajas, Turnos y Movimientos de Efectivo en apps/cash/

* **Objetivo:** Construir la aplicación `apps/cash/` y sus modelos de datos para puestos físicos de atención (Cajas), sesiones operativas de trabajo con dotación de fondo inicial y arqueo (Turnos) y trazabilidad inmutable de entradas y salidas de efectivo (Movimientos), cumpliendo las normativas RF-22, RF-23, RF-24 y RN05.
* **Aportes y Solución con IA:**
  * **Modelado de Dominio (`apps/cash/models.py`):**
    * `CashRegister` (alias `Caja`): Representación de la terminal física en ventanilla, código unívoco, sucursal, estado operativo (`CLOSED`, `OPEN`, `MAINTENANCE`, `INACTIVE`), cajero asignado y bloqueo de apertura para cajas deshabilitadas.
    * `CashShift` (alias `TurnoCaja`): Ciclo de vida de la jornada, fondo inicial por divisa (`initial_balances_json`), saldos teóricos esperados (`expected_balances_json`), conteo físico de arqueo (`final_balances_json`) y cálculo matemático de diferencias (`difference_balances_json`) con categorización en `RECONCILED` o `DISCREPANCY`.
    * `CashMovement` (alias `MovimientoEfectivo`): Auditoría forense inmutable de movimientos físicos (8 tipos formales, flujos `IN`/`OUT`, saldos anteriores y resultantes, divisa, comprobantes e inmutabilidad garantizada bloqueando `save()` y `delete()`).
  * **Capa de Servicios de Dominio (`apps/cash/services.py`):**
    * `open_shift`: Apertura atómica con validación de RN05 (caja libre y cajero sin turnos paralelos), generación de movimientos de fondo inicial y transición de estado.
    * `register_movement`: Registro atómico de movimientos con cálculo de saldos y prevención de descubiertos (`InsufficientCashBalanceError`).
    * `register_transaction_cash`: Integración con transacciones cambiarias presenciales generando cobros y entregas físicas.
    * `close_shift`: Arqueo físico formal y cálculo matemático de descuadres.
    * `get_shift_summary`: Reporte financiero consolidado por divisa.
  * **Administración y Documentación:**
    * Panel de administración Django (`apps/cash/admin.py`) con badges visuales, filtros y modo estricto de solo lectura para auditoría.
    * Documentación Sphinx con módulo `cash.rst` integrado en `modules.rst` (compilación limpia con 0 errores y 0 advertencias).
  * **Verificación y Calidad:**
    * Suite automatizada de 18 pruebas unitarias e integradas (`apps/cash/tests.py`) cubriendo todo el ciclo de vida y casos de borde (100% OK).
    * Suite completa del proyecto: **518 tests aprobados al 100% de éxito (OK)**, 0 fallos, sin regresiones.
* **Archivos intervenidos:**
  * `apps/cash/__init__.py`
  * `apps/cash/apps.py`
  * `apps/cash/models.py`
  * `apps/cash/services.py`
  * `apps/cash/admin.py`
  * `apps/cash/tests.py`
  * `apps/cash/migrations/0001_initial.py`
  * `apps/__init__.py`
  * `config/settings/base.py`
  * `docs/sphinx/source/cash.rst`
  * `docs/sphinx/source/modules.rst`
  * `docs/documentacion/SCRUM-114.md`
  * `docs/documentacion/Proyecto/RESOLUCION_TAREAS_IA.md`
  * `docs/chat_ia.md`


---

### 23. SCRUM-115: Vistas y formularios para Apertura, Registro de Efectivo y Cierre con Arqueo de Caja

* **Objetivo:** Desarrollar en `apps/cash/` las vistas basadas en clases (CBV), formularios especializados y plantillas web responsivas para la apertura de turnos con fondo inicial (RF-22, RN05), monitoreo de saldos en tiempo real, registro de movimientos manuales (RF-24) y protocolo de cierre con arqueo ciego que compare el saldo contable contra el físico y determine faltantes o sobrantes (RF-23).
* **Aportes y Solución con IA:**
  * **Formularios con Soporte Multidivisa Dinámico (`apps/cash/forms.py`):**
    * `CashShiftOpenForm`: Selección de ventanilla disponible y generación dinámica de campos de fondo inicial por cada divisa activa (`initial_PYG`, `initial_USD`, etc.) con step y decimales correspondientes.
    * `CashMovementForm`: Registro de aportes manuales, remesas a tesorería y ajustes con validación en tiempo real para impedir descubiertos o saldos negativos en caja.
    * `BlindReconciliationForm`: Protocolo de arqueo ciego que oculta al cajero los saldos calculados por el sistema y recoge el conteo físico real de billetes en gaveta por divisa.
  * **Vistas Basadas en Clases (`apps/cash/views.py`):**
    * `CashDashboardView`: Panel de control en tiempo real con saldos por moneda, estado del turno actual, accesos rápidos y últimos movimientos.
    * `CashShiftOpenView`: Apertura formal de jornada con dotación inicial y captura de credenciales Keycloak.
    * `CashMovementCreateView`: Formulario de aportes y retiros con trazabilidad inmutable.
    * `CashShiftCloseView`: Protocolo de arqueo ciego de ventanilla.
    * `CashShiftDetailView` y `CashShiftReceiptView`: Acta formal de arqueo con comparativa contable vs física, determinación de sobrante/faltante/cuadrado, desglose de movimientos y formato imprimible para auditoría.
    * `CashShiftListView` y `CashRegisterListView`: Auditoría y monitoreo histórico con filtros por estado y caja.
    * `CashShiftStatusApiView`: Endpoint JSON para actualización de saldos en vivo.
  * **Plantillas Web y Navegación (`templates/cash/` y `templates/base.html`):**
    * 7 plantillas completas con estilos acordes al diseño de Global Exchange, feedback visual de descuadres y enlace `💵 Cajas` en el menú superior para roles de operador y administrador.
  * **Documentación y Calidad:**
    * Módulo `docs/sphinx/source/cash.rst` actualizado con autodoc de `forms`, `views` y `urls`. Compilación de Sphinx limpia (`build succeeded`).
    * Suite automatizada de pruebas ampliada a **36 tests en `apps/cash/tests.py`** (100% OK).
    * Suite global del proyecto: **536 tests aprobados al 100% de éxito (OK)**, 0 fallos, sin regresiones.
* **Archivos intervenidos:**
  * `apps/cash/forms.py`
  * `apps/cash/views.py`
  * `apps/cash/urls.py`
  * `apps/cash/tests.py`
  * `config/urls.py`
  * `templates/base.html`
  * `templates/cash/dashboard.html`
  * `templates/cash/shift_open.html`
  * `templates/cash/movement_create.html`
  * `templates/cash/shift_close.html`
  * `templates/cash/shift_detail.html`
  * `templates/cash/shift_list.html`
  * `templates/cash/register_list.html`
  * `docs/sphinx/source/cash.rst`
  * `docs/documentacion/SCRUM-115.md`
  * `docs/documentacion/Proyecto/RESOLUCION_TAREAS_IA.md`
  * `docs/chat_ia.md`

---

### 24. SCRUM-116: Configuración de Rol Cajero, permisos RBAC, blindaje de vistas y Módulo de Inventario de Billetes por Denominación

* **Objetivo:** Incorporar en Keycloak y en `authentication/permissions.py` el rol Cajero y los mixins `@cajero_required` / `CashierRequiredMixin` para restringir el acceso a los módulos de apertura, cobranza y arqueo exclusivamente a operadores autorizados, aislando los turnos por usuario; e implementar el módulo de inventario físico de billetes por moneda y denominación para bóveda central y cajas con apertura, operación presencial, arqueo ciego y control administrativo.
* **Aportes y Solución con IA:**
  * **Configuración en Keycloak (`keycloak/imports/realm-export.json`):**
    * Definición formal del rol de realm `cajero` en el archivo de exportación del realm.
    * Creación en vivo del rol en `GlobalExchangeRealm` mediante `kcadm.sh`.
    * Mapeo de claims OIDC (`realm_roles`) en `authentication/backends.py` asegurando la sincronización de usuarios hacia el grupo nativo `'cajero'`.
  * **Permisos, Jerarquía y Aislamiento (`authentication/permissions.py`):**
    * Actualización de `normalize_roles` y `has_role` estableciendo la jerarquía de herencia: Admin $\ge$ Operator $\ge$ Cajero $\ge$ User.
    * Función `verify_shift_ownership`: Valida que el usuario sea el cajero titular del turno o cuente con privilegios de supervisión transversal (`admin`/`operator`).
    * Decorador `@cajero_required`: Restringe FBVs a usuarios autorizados de ventanilla.
    * Mixin `CashierRequiredMixin`: Hereda de `RoleRequiredMixin` protegiendo CBVs contra accesos no autorizados.
    * Mixin `ShiftOwnershipRequiredMixin`: Control automático de propiedad y aislamiento de turnos.
  * **Contexto Global y UI (`authentication/context_processors.py`, `auth_tags.py`, `templates/base.html`):**
    * Inyección de `is_cajero`, `primary_role='Cajero'` y `primary_role_code='cajero'` en el procesador de contexto `auth_roles`.
    * Soporte para filtros `has_role:"cajero"` y badge visual `<span class="role-badge role-cajero">💵 Cajero</span>`.
    * Separación en el navbar del acceso `💵 Cajas` accesible para cajeros, operadores y administradores.
  * **Blindaje de Vistas de Caja (`apps/cash/views.py`):**
    * Actualización de `CashBaseMixin` para heredar de `CashierRequiredMixin`.
    * Aislamiento estricto por usuario en `CashShiftCloseView`, `CashShiftDetailView`, `CashShiftReceiptView` y `CashShiftStatusApiView` lanzando `PermissionDenied` (HTTP 403) ante intentos de consulta o cierre de turnos ajenos.
    * Filtrado automático de turnos por cajero titular en `CashShiftListView`.
  * **Módulo de Inventario Físico de Billetes (`apps/cash/inventory_models.py`, `inventory_services.py`):**
    * Modelos: `Vault`, `CurrencyDenomination`, `BanknoteInventory` (stock no negativo con validación en `clean()`), `InitialFloatConfig`, `BanknoteMovement` (auditoría forense inmutable) y `ShiftDenominationCount` (control y arqueo detallado por turno).
    * Nuevos estados del sistema: `CashRegisterStatus.PENDING_CONTROL` y `ShiftStatus.PENDING_REVIEW` integrados al ciclo de vida de caja.
    * `InventoryService`:
      * `open_shift_inventory`: Transferencia atómica de dotación inicial desde bóveda a caja para divisas con tasa activa, con soporte de dotación parcial configurable (`allow_partial_fill`).
      * `register_exchange_operation`: Actualización de stock en caja para billetes recibidos y entregados, validando stock físico antes de confirmar egresos (`InsufficientRegisterStockError`).
      * `submit_cashier_count`: Declaración de arqueo físico por el cajero (arqueo ciego), cálculo de diferencias y transición a `PENDING_REVIEW` / `PENDING_CONTROL`.
      * `approve_reconciliation`: Resolución por el administrador con acciones `APPROVE` (transfiere a bóveda y cierra), `REJECT` (devuelve a `OPEN` para reconteo) y `APPROVE_WITH_ADJUSTMENT` (cantidades ajustadas con motivo obligatorio).
      * `get_register_stock_summary`, `get_vault_stock_summary` y `vault_deposit`.
  * **Vistas, Rutas y Plantillas de Inventario (`apps/cash/inventory_views.py`, `inventory_urls.py`, `templates/cash/`):**
    * `VaultDashboardView` y `VaultDepositView` (acceso exclusivo administrador).
    * `ShiftInventoryView` (stock físico del puesto de atención para cajero/operador).
    * `CashierDenominationCountView` (formulario de arqueo ciego por denominación para el cajero titular).
    * `AdminReconciliationListView` y `AdminReconciliationActionView` (revisión y aprobación/ajuste/rechazo de arqueos por el administrador).
    * Plantillas dark-theme responsivas: `vault_dashboard.html`, `vault_deposit.html`, `shift_inventory.html`, `cashier_denomination_count.html`, `admin_reconciliation_list.html` y `admin_reconciliation_detail.html`.
  * **Administrador Django (`apps/cash/admin.py`):**
    * Registro de `VaultAdmin`, `CurrencyDenominationAdmin`, `BanknoteInventoryAdmin`, `InitialFloatConfigAdmin`, `BanknoteMovementAdmin` y el inline `ShiftDenominationCountInline` dentro de `CashShiftAdmin`.
  * **Calidad y Verificación:**
    * 9 pruebas en `authentication/tests.py` (`CajeroRoleAndShiftIsolationTests`) -> 70 tests OK.
    * 9 pruebas en `apps/cash/tests.py` (`CashRBACAndShiftIsolationTests`) -> 45 tests OK.
    * 27 pruebas en `apps/cash/tests_inventory.py` (`InventoryModelTests`, `InventoryServiceOpenTests`, `InventoryServiceOperationTests`, `InventoryServiceReconciliationTests`, `InventoryServiceStockSummaryTests`) -> 27 tests OK.
    * Suite global del proyecto: **581 tests aprobados al 100% de éxito (OK)**, 0 fallos, sin regresiones.
    * Compilación limpia de documentación Sphinx (`build succeeded`).
* **Archivos intervenidos:**
  * `keycloak/imports/realm-export.json`
  * `authentication/backends.py`
  * `authentication/permissions.py`
  * `authentication/context_processors.py`
  * `authentication/templatetags/auth_tags.py`
  * `authentication/tests.py`
  * `templates/base.html`
  * `apps/cash/models.py`
  * `apps/cash/inventory_models.py`
  * `apps/cash/inventory_services.py`
  * `apps/cash/inventory_views.py`
  * `apps/cash/inventory_urls.py`
  * `apps/cash/urls.py`
  * `apps/cash/admin.py`
  * `apps/cash/migrations/0002_vault_alter_cashregister_status_and_more.py`
  * `apps/cash/views.py`
  * `apps/cash/tests.py`
  * `apps/cash/tests_inventory.py`
  * `templates/cash/vault_dashboard.html`
  * `templates/cash/vault_deposit.html`
  * `templates/cash/shift_inventory.html`
  * `templates/cash/cashier_denomination_count.html`
  * `templates/cash/admin_reconciliation_list.html`
  * `templates/cash/admin_reconciliation_detail.html`
  * `docs/documentacion/SCRUM-116.md`

---

### 25. SCRUM-117: Arquitectura desacoplada para Facturación Electrónica (InvoiceProvider y MockInvoiceProvider)

* **Objetivo:** Diseñar en la nueva aplicación modular `apps/invoicing/` el patrón Strategy/Adapter con la interfaz base `InvoiceProvider` y la implementación simulada `MockInvoiceProvider` que retorne CDCs válidos de 44 dígitos (Módulo 11 oficial de DNIT/SET), estados SIFEN Aprobado y KUDE/XML locales representativos, asegurando que el desarrollo local y las pruebas unitarias ejecuten con 0 consumo de cuota real de la API de Factura Segura, basándose en la especificación técnica "API de Factura Segura para ESI v01".
* **Aportes y Solución con IA:**
  * **Patrón Strategy / Adapter y DTOs (`apps/invoicing/`):**
    * Interfaz abstracta base `InvoiceProvider` (`apps/invoicing/providers/base.py`) formalizando las operaciones oficiales ESI: `calcular_de`, `generar_de`, `get_estado_sifen`, `sol_cancelacion`, `sol_inutilizacion`, `dwn_kude`, `dwn_xml` y `emitir_factura`.
    * DTOs tipados en `apps/invoicing/types.py`: `InvoiceResponse`, `StatusResponse`, `CalculationResult` y enum `EstadoSifenEnum`.
    * Jerarquía de excepciones en `apps/invoicing/exceptions.py`: `InvoicingError`, `InvoiceProviderError`, `QuotaExhaustedError`, `LiveModeDisabledError`, `InvoiceValidationError`.
  * **Motor Matemático SIFEN Canónico (`apps/invoicing/calculators.py`):**
    * Algoritmo reglamentario de Módulo 11 (`compute_mod11_dv`) para RUC y claves de acceso.
    * Generador oficial de Clave de Acceso CDC de 44 dígitos numéricos (`generate_cdc`).
    * Implementación exacta de las fórmulas del manual ESI (páginas 17-21) para ítems gravados (10% y 5%), gravado parcial, exentos y exonerados, así como cálculo de bases imponibles y liquidación global de IVA.
  * **Simulador de Alta Fidelidad (`MockInvoiceProvider`):**
    * Generación de CDCs de 44 dígitos con checksum válido.
    * Generador autónomo de PDF binario KuDE 1.4 sin librerías externas.
    * Generador de XML firmado representativo bajo espacio de nombres `http://ekuatia.set.gov.py/sifen/xsd` (`rDE`).
    * Registro en memoria para trazabilidad en pruebas de estados SIFEN, cancelaciones e inutilizaciones sin llamadas externas.
  * **Adaptador Real y Blindaje (`FacturaSeguraProvider` y Factory):**
    * Implementación del protocolo envelope ESI (`/misife00/v1/esi`) y login (`/login?include_auth_token`).
    * Blindaje estricto de seguridad: bloqueo con `LiveModeDisabledError` si `FACTURA_SEGURA_LIVE_ENABLED=False`.
    * Selector dinámico en `apps/invoicing/providers/factory.py` (`get_invoice_provider`, `set_invoice_provider`, `reset_invoice_provider`).
  * **Verificación y Calidad:**
    * Suite automatizada de **25 pruebas unitarias e integración en `apps/invoicing/tests.py`** con **93% de cobertura**.
    * Suite completa del proyecto: **561 tests aprobados al 100% de éxito (OK)**, 0 fallos, 0 regresiones.
    * Compilación limpia de Sphinx con el nuevo módulo `invoicing.rst` (`build succeeded`).
* **Archivos intervenidos:**
  * `apps/invoicing/__init__.py`
  * `apps/invoicing/apps.py`
  * `apps/invoicing/exceptions.py`
  * `apps/invoicing/types.py`
  * `apps/invoicing/calculators.py`
  * `apps/invoicing/providers/__init__.py`
  * `apps/invoicing/providers/base.py`
  * `apps/invoicing/providers/mock.py`
  * `apps/invoicing/providers/facturasegura.py`
  * `apps/invoicing/providers/factory.py`
  * `apps/invoicing/tests.py`
  * `apps/__init__.py`
  * `config/settings/base.py`
  * `config/settings/test.py`
  * `docs/sphinx/source/invoicing.rst`
  * `docs/sphinx/source/modules.rst`
  * `docs/documentacion/SCRUM-117.md`
  * `docs/documentacion/Jira workflow/TAREAS.md`
  * `docs/documentacion/Proyecto/RESOLUCION_TAREAS_IA.md`
  * `docs/chat_ia.md`

---

### 26. SCRUM-118: Modelado de Factura Electrónica y persistencia de CDC, estados SIFEN, KuDE PDF y XML

* **Objetivo:** Implementar en el módulo canónico `apps/invoicing/models.py` el modelo persistente `FacturaElectronica` vinculado `OneToOne` a `transactions.Transaction`, con campos para CDC (44 dígitos), número de factura, RUC emisor/receptor, condición de venta, `estado_sifen`, `respuesta_sifen_raw`, XML firmado, KuDE PDF y bandera de seguridad `es_simulada`.
* **Aportes y Solución con IA:**
  * **Modelo Canónico `FacturaElectronica` (`apps/invoicing/models.py`):**
    * Vínculo `OneToOneField` con `transactions.Transaction` mediante `related_name='factura_sifen'` (evitando colisiones con modelos legacy).
    * Clave de Acceso (CDC) de 44 dígitos con índice único y búsqueda indexada.
    * Numeración legal oficial `001-001-0000001` y timbrado fiscal.
    * Campos de auditoría tributaria: RUC y razón social de emisor y receptor, condición de venta (`CONTADO`, `CREDITO`), monto total y moneda.
    * Enumeración formal de 10 estados de autorización en SIFEN (`EstadoSifen`), descripción oficial y protocolo de autorización.
    * Persistencia de respuesta cruda en JSON (`respuesta_sifen_raw`) para trazabilidad forense.
    * Almacenamiento dual de artefactos tributarios: `xml_firmado` en texto plano y archivos físicos binarios en `FileField` para XML (`invoicing/xml/%Y/%m/`) y KuDE PDF (`invoicing/kude/%Y/%m/`).
    * Bandera de seguridad `es_simulada` con valor predeterminado `True` (cero consumo accidental de cuota).
    * Propiedades de conveniencia: `cdc_formatted` (11 bloques de 4 dígitos), `is_aprobado`, `is_cancelado`, `is_inutilizado`.
    * Métodos de utilidad: `save_xml_content()` y `save_pdf_content()`.
    * 4 índices compuestos y específicos para optimizar consultas de auditoría y estado.
  * **Servicio de Dominio `InvoiceService` (`apps/invoicing/services.py`):**
    * Orquestación transaccional con `transaction.atomic` en `create_from_response()`, persisting metadata, XML y PDF.
    * Actualización atómica de estados con bloqueo pesimista en `update_estado()`.
    * Consulta/creación idempotente en `get_or_create_for_transaction()`.
    * Normalizador defensivo de strings de estado `_map_estado()`.
  * **Panel de Administración (`apps/invoicing/admin.py`):**
    * Panel de auditoría inmutable con todos los campos en `readonly_fields`.
    * Badges de colores HTML según el estado oficial de SIFEN (`estado_sifen_badge`).
    * Formateo y truncamiento visual del CDC de 44 dígitos.
    * Filtros laterales por estado, condición de venta, moneda y bandera simulada.
  * **Migraciones y Documentación:**
    * Migración `0001_initial.py` en `apps/invoicing/migrations/`.
    * Actualización de `invoicing.rst` en Sphinx para incluir `models`, `services` y `admin`.
    * Recompilación limpia de Sphinx HTML (`build succeeded`).
  * **Verificación y Calidad:**
    * 25 nuevas pruebas unitarias en `apps/invoicing/tests.py` (50 tests en la app).
    * Suite global completa: **631 tests aprobados al 100% de éxito (OK)**, 0 fallos, 0 regresiones.
* **Archivos intervenidos:**
  * `apps/invoicing/models.py`
  * `apps/invoicing/migrations/0001_initial.py`
  * `apps/invoicing/admin.py`
  * `apps/invoicing/services.py`
  * `apps/invoicing/__init__.py`
  * `apps/invoicing/tests.py`
  * `docs/sphinx/source/invoicing.rst`
  * `docs/documentacion/SCRUM-118.md`
  * `docs/documentacion/Jira workflow/TAREAS.md`
  * `docs/documentacion/Proyecto/RESOLUCION_TAREAS_IA.md`
  * `docs/chat_ia.md`

### 27. SCRUM-119: Vistas y Endpoints para Consulta, Visualización y Descarga de KuDE PDF y XML Firmado

* **Objetivo:** Implementar vistas web, endpoints REST y componentes AJAX para visualización integrada del KuDE, descarga directa de PDF/XML firmado y sincronización en tiempo real del estado SIFEN.
* **Aportes y Solución con IA:**
  * Card integrada de KuDE en `transaction_detail.html` con CDC formateado, badge de estado, botones de descarga y botón AJAX de sincronización SIFEN.
  * 5 vistas/endpoints en `apps/invoicing/views.py`: `FacturaElectronicaDetailView`, `FacturaElectronicaPdfDownloadView`, `FacturaElectronicaXmlDownloadView`, `FacturaElectronicaSifenSyncAjaxView`, `FacturaConsultaApiView`.
  * Endpoint transaccional `TransactionSifenSyncAjaxView` en `transactions/kude_views.py`.
  * `InvoicingAccessMixin` con control IDOR estricto por `CustomerUserAssignment`.
  * Enriquecimiento de `TransactionDetailView.get_context_data` con auto-emisión de factura.
  * 11 pruebas unitarias en `InvoicingViewsTests`.
  * Suite global: **642/642 tests OK**, Sphinx: `build succeeded`.
* **Archivos intervenidos:**
  * `apps/invoicing/views.py`
  * `apps/invoicing/urls.py`
  * `config/urls.py`
  * `transactions/kude_views.py`
  * `transactions/urls.py`
  * `transactions/views.py`
  * `templates/transactions/transaction_detail.html`
  * `templates/transactions/kude.html`
  * `apps/invoicing/__init__.py`
  * `apps/invoicing/providers/mock.py`
  * `apps/invoicing/tests.py`
  * `docs/sphinx/source/invoicing.rst`
  * `docs/documentacion/SCRUM-119.md`
  * `docs/documentacion/Jira workflow/TAREAS.md`
  * `docs/documentacion/Proyecto/RESOLUCION_TAREAS_IA.md`
  * `docs/chat_ia.md`

### 28. SCRUM-120: Protocolo de Cuota y Cliente Real FacturaSeguraClient con Reserva Blindada de 10 Pruebas

* **Objetivo:** Implementar en pps/invoicing/ el cliente HTTP nativo FacturaSeguraClient para conexión con el PAC homologado SIFEN bajo estándar ESI v01, blindado por la bandera FACTURA_SEGURA_LIVE_ENABLED=True y gobernado por un protocolo estricto de cuota que reserva 10 llamadas exclusivas para la presentación y QA.
* **Aportes y Solución con IA:**
  * Implementado FacturaSeguraClient en pps/invoicing/client.py con operaciones login, calcular_de, generar_de, get_estado_sifen, dwn_kude, dwn_xml, sol_cancelacion, sol_inutilizacion.
  * Protocolo de cuota estricto y thread-safe con 	hreading.Lock que bloquea peticiones ordinarias con QuotaShieldExhaustedError al alcanzar el umbral comercial, protegiendo 10 unidades exclusivas para la presentación.
  * Jerarquía de excepciones en pps/invoicing/exceptions.py: QuotaShieldExhaustedError, TestQuotaExhaustedError y PresentationQuotaExhaustedError.
  * Integración con FacturaSeguraProvider (pps/invoicing/providers/facturasegura.py) delegando el transporte HTTP en FacturaSeguraClient.
  * Re-exportación unificada en pps/invoicing/__init__.py.
  * 17 pruebas unitarias en FacturaSeguraClientAndQuotaProtocolTests alcanzando 78 tests en pps.invoicing.
  * Suite global: **659/659 tests OK**, Sphinx: uild succeeded (0 warnings).
* **Archivos intervenidos:**
  * pps/invoicing/client.py
  * pps/invoicing/exceptions.py
  * pps/invoicing/providers/facturasegura.py
  * pps/invoicing/__init__.py
  * pps/invoicing/tests.py
  * docs/sphinx/source/invoicing.rst
  * docs/documentacion/SCRUM-120.md
  * docs/documentacion/Jira workflow/TAREAS.md
  * docs/documentacion/Proyecto/RESOLUCION_TAREAS_IA.md
  * docs/chat_ia.md

---

### 29. SCRUM-123: Orquestación transaccional atómica de operaciones en efectivo con caja y facturación

* **Objetivo:** Extender `apps/transactions/services.py` con `TransactionService.process_cash_payment()` para vincular el cobro/pago en efectivo con el turno de caja activo, generar el MovimientoCaja correspondiente, transicionar la transacción a COMPLETADA y disparar de forma atómica la emisión de la Factura Electrónica.
* **Aportes y Solución con IA:**
  * **Orquestación en `TransactionService.process_cash_payment()` (`transactions/services.py`):**
    * Operación atómica estricta bajo decorador `@transaction.atomic` y bloqueo pesimista con `select_for_update()`.
    * Validación de estados previos: rechaza transacciones ya completadas o canceladas (`ValidationError`).
    * Resolución y validación flexible del turno de caja (`CashShift`), aceptando instancias de `CashShift`, `CashRegister`, identificadores numéricos o por inferencia automática del turno abierto asignado al cajero.
    * Verificación rigurosa de disponibilidad de efectivo físico en caja; ante fondos insuficientes se dispara `InsufficientCashBalanceError` y se realiza rollback completo de la transacción.
    * Generación inmutable de movimientos de cobro y entrega (`CashMovement` / `MovimientoCaja`) registrando divisas, importes, cajero y `denominations_json` con desglose de billetes físicos.
    * Transición irreversible de la orden a `COMPLETADA`, seteando `pasarela='EFECTIVO'` y `referencia_externa=f"CASH-{caja}-{tx.id}"`.
    * Disparo atómico de la facturación electrónica dual: `FacturaElectronica` SIFEN (vía `apps.invoicing`) y `ElectronicInvoice` KuDE (vía `transactions.kude_service`).
    * Trazabilidad completa con Keycloak User ID (`keycloak_user_id`) para fines de auditoría forense (RF-24).
  * **Ampliación de Dominio y Servicios:**
    * Incorporación del alias `MovimientoCaja = CashMovement` en `apps/cash/models.py`.
    * Soporte de `denominations_in` y `denominations_out` en `CashService.register_transaction_cash()`.
    * Enrutamiento de compatibilidad en `apps/__init__.py` para `apps.transactions.models` y `apps.transactions.services`.
    * Fix defensivo en `MockInvoiceProvider.emitir_factura` para tolerar clientes sin RUC explícito.
  * **Pruebas y Verificación:**
    * 11 nuevas pruebas unitarias y de integración en `transactions/tests_cash_orchestration.py`.
    * Suite global completa: **659 tests aprobados al 100% (OK)** sin regresiones.
* **Archivos intervenidos:**
  * `transactions/services.py`
  * `apps/cash/models.py`
  * `apps/cash/services.py`
  * `apps/__init__.py`
  * `apps/invoicing/providers/mock.py`
  * `transactions/tests_cash_orchestration.py`
  * `transactions/tests.py`
  * `docs/documentacion/SCRUM-123.md`
  * `docs/documentacion/Proyecto/RESOLUCION_TAREAS_IA.md`
  * `docs/chat_ia.md`

---

### 30. SCRUM-136: Selector dinámico multidivisa y cotización cruzada en Kiosko

* **Objetivo:** Modificar `transactions/kiosk_views.py` y `templates/kiosk/kiosk_home.html` para permitir seleccionar cualquier divisa origen y destino dinámicamente con actualización reactiva de tasas y montos en tiempo real, soportando pares directos, inversos y cotizaciones cruzadas.
* **Aportes y Solución con IA:**
  * **Motor Unificado `KioskQuoteResolver` (`transactions/kiosk_views.py`):**
    * Resolución de cotizaciones directas (`source → target`), inversas (`target → source`) y **cruzadas** vía moneda pivote (priorizando `PYG` y soportando cualquier otra moneda puente activa como `USD` o `EUR`).
    * Soporte completo para ingreso de monto en origen (`amount_mode='source'`) o en destino (`amount_mode='target'`), aplicando bonificaciones de spread, comisiones por segmento y límites operativos.
    * Integración en `KioskQuoteApiView` y `KioskTransactApiView` manteniendo compatibilidad retroactiva con los parámetros `currency` y `operation_type`.
  * **Interfaz Táctil Reactiva (`templates/kiosk/kiosk_home.html`):**
    * Selectores duales dinámicos de divisa origen ("Entrego") y destino ("Recibo") para todas las monedas activas, con botón táctil de inversión (`⇄`) y auto-intercambio inteligente.
    * Toggle de dirección de monto, botones de montos rápidos adaptativos por moneda y teclado numérico con soporte decimal (`.`).
    * Visualización en tiempo real de ruta de conversión cruzada (`⚡ Cotización Cruzada Activa`), desglose de piernas intermedias, tasa neta y tasa inversa sin condiciones de carrera (`quoteSeq`).
  * **Pruebas y Verificación:**
    * 10 nuevas pruebas unitarias e integración en `transactions/tests/test_kiosk_multicurrency.py`.
    * Verificación completa de regresión en la suite de Kiosco (55 tests OK) y suite global del proyecto.
* **Archivos intervenidos:**
  * `transactions/kiosk_views.py`
  * `templates/kiosk/kiosk_home.html`
  * `transactions/tests/test_kiosk_multicurrency.py`
  * `docs/documentacion/SCRUM-136.md`
  * `docs/documentacion/Proyecto/RESOLUCION_TAREAS_IA.md`
  * `docs/chat_ia.md`

---

### 31. SCRUM-138: Vinculación y visualización compartida de transacciones entre Usuario y Cliente

* **Objetivo:** Ajustar `transactions/kiosk_views.py` para que al identificar al cliente por RUC/CI se detecte su relación en `CustomerUserAssignment` y se popule `transaction.usuario`, permitiendo ver la orden en `transaction_list.html` tanto por el usuario autenticado como por operadores. Expandir las reglas de visibilidad en las vistas de listado, detalle y checkout de transacciones.
* **Aportes y Solución con IA:**
  * **Resolución de Usuario en Kiosco (`transactions/kiosk_views.py`):**
    * Helper `_get_primary_customer_assignment(cliente)`: busca la asignación activa principal en `CustomerUserAssignment` priorizando `is_primary_representative` y `assigned_at`.
    * Helper `_resolve_kiosk_transaction_user(request, cliente)`: resuelve el usuario Django a asociar en `Transaction.usuario` con prioridad: (1) usuario autenticado con asignación activa, (2) usuario vinculado principal del cliente, (3) usuario autenticado (operador), (4) `None`.
    * `KioskCustomerLookupApiView` ahora retorna `has_linked_user`, `linked_user_id` y `linked_username`.
    * `KioskTransactApiView.post()` invoca `_resolve_kiosk_transaction_user()` y asigna `tx.usuario` antes de persistir.
  * **Visibilidad Expandida de Transacciones (`transactions/views.py`):**
    * Helper `_get_user_transaction_visibility_filter(request, cliente)`: construye filtro `Q` que incluye `tx.usuario`, `CustomerUserAssignment` y cliente activo en sesión.
    * `TransactionListView`, `TransactionDetailView` y `TransactionPaymentCheckoutView` usan el filtro expandido con `.distinct()` para usuarios no-staff.
    * Se agregó `has_role()` para detectar admin/operator además de `is_staff`/`is_superuser`.
  * **Interfaz de Listado (`templates/transactions/transaction_list.html`):**
    * Línea secundaria mostrando nombre del cliente y usuario asociado a cada transacción.
  * **Pruebas y Verificación:**
    * 4 nuevas pruebas unitarias e integración en `transactions/tests/test_scrum_138_kiosk_user_link.py`.
    * Suite global completa: **687 tests aprobados al 100% (OK)** sin regresiones.
* **Archivos intervenidos:**
  * `transactions/kiosk_views.py`
  * `transactions/views.py`
  * `templates/transactions/transaction_list.html`
  * `transactions/tests/test_scrum_138_kiosk_user_link.py`
  * `docs/documentacion/SCRUM-138.md`
  * `docs/documentacion/Proyecto/RESOLUCION_TAREAS_IA.md`
  * `docs/chat_ia.md`

---

### 32. SCRUM-145: Restricción de efectivo en órdenes web y visibilidad clara de Kiosco para clientes

* **Objetivo:** Modificar `payments/forms.py` y vistas/formularios de transacciones web para excluir el método de pago en efectivo (`EFECTIVO`) cuando el cliente opera online, añadiendo en el menú y panel del cliente un banner y acceso claro al Kiosco Presencial.
* **Aportes y Solución con IA:**
  * **Exclusión en Medios de Pago (`payments/forms.py`):**
    * `PaymentMethodForm.__init__` filtra `tipo_medio.choices` para excluir `PaymentMethod.TipoMedio.EFECTIVO` en el canal web y API.
  * **Exclusión en Órdenes Web (`transactions/forms.py`, `transactions/views.py`):**
    * `TransactionOrderForm.__init__` excluye `EFECTIVO` del queryset de `medio_pago_origen`.
    * `TransactionCreateView` excluye `EFECTIVO` al resolver el medio predeterminado.
    * `TransactionCreateApiView` rechaza con HTTP `400` cualquier `medio_pago_id` de tipo `EFECTIVO`, redirigiendo conceptualmente al Kiosco Presencial.
  * **Visibilidad de Kiosco Presencial (`templates/base.html`, `templates/home.html`, `templates/transactions/transaction_create.html`):**
    * Enlace `🏧 Kiosco Presencial` en el menú de navegación principal.
    * Banner destacado en `templates/home.html` para clientes (`not user.is_staff and not user.is_superuser`) con botón directo a `/kiosk/`.
    * Aviso en `templates/transactions/transaction_create.html` para operaciones en efectivo.
  * **Pruebas y Verificación:**
    * 8 nuevas pruebas unitarias e integración en `transactions/tests/test_scrum_145_cash_web_restriction.py`.
    * Suite global completa: **691/691 tests OK** sin regresiones.
* **Archivos intervenidos:**
  * `payments/forms.py`
  * `transactions/forms.py`
  * `transactions/views.py`
  * `templates/base.html`
  * `templates/home.html`
  * `templates/transactions/transaction_create.html`
  * `transactions/tests/test_scrum_145_cash_web_restriction.py`
  * `docs/documentacion/SCRUM-145.md`

---

### 33. SCRUM-146: Fix del botón eliminar cliente con confirmación y baja lógica segura

* **Objetivo:** Reparar `ClienteDeleteView` en `customers/views.py` y la plantilla de confirmación `cliente_confirm_delete.html` para corregir el envío del formulario y ejecutar inactivación lógica (`is_active=False`) cuando existan transacciones o cuentas vinculadas, evitando excepciones de clave foránea.
* **Aportes y Solución con IA:**
  * **Baja Lógica Segura en Backend (`customers/views.py`):**
    * Helper `_get_cliente_linked_summary(cliente)` para inspeccionar transacciones, medios de pago/acreditación y asignaciones de usuario.
    * Helper `_safe_delete_or_inactivate_cliente(cliente)` con manejo defensivo de `ProtectedError` e `IntegrityError` que aplica `is_active = False` ante cualquier vínculo y borrado físico solo si el cliente está libre.
    * Integrado tanto en `ClienteDeleteView` (web) como en `ClienteDetailAPIView.delete()` (API REST).
  * **Corrección de Confirmación Frontend (`templates/customers/cliente_confirm_delete.html`):**
    * Corrección del bug JS donde `btn.disabled = true` en el evento `click` bloqueaba el `submit` del formulario, moviéndolo al evento `submit` de `#deleteCustomerForm`.
    * Mensajería adaptativa diferenciando baja lógica segura vs. eliminación definitiva.
  * **Pruebas y Verificación:**
    * 5 nuevas pruebas unitarias e integración en `customers/tests_scrum_146_safe_delete.py`.
    * Suite global completa: **688/688 tests OK** sin regresiones.
* **Archivos intervenidos:**
  * `customers/views.py`
  * `templates/customers/cliente_confirm_delete.html`
  * `customers/tests_scrum_146_safe_delete.py`
  * `docs/documentacion/SCRUM-146.md`
  * `docs/documentacion/Proyecto/RESOLUCION_TAREAS_IA.md`
  * `docs/chat_ia.md`

---

### 34. SCRUM-137: Servicio de validación de saldo en caja y asentamiento atómico de movimientos

* **Objetivo:** Extender `transactions/services.py` para consultar disponibilidad de saldo y denominaciones en el `TurnoCaja` antes de procesar el pago, generar atómicamente los `MovimientoCaja` de ingreso y egreso, y conectar el Kiosco con los turnos activos del Módulo de Caja.
* **Aportes y Solución con IA:**
  * **Pre-validación de Saldo y Denominaciones (`transactions/services.py`):**
    * Métodos `resolve_active_cash_shift()` y `check_cash_shift_availability()` con validación de saldo en `CashShift` y composición óptima de billetes (`_compute_denomination_breakdown`) sobre `BanknoteInventory` y `denominations_breakdown_json`.
    * Extensión de `process_cash_payment()` con bloqueo pesimista (`select_for_update`), soporte de divisas bidireccionales (`currency_in`/`currency_out`) y sincronización con `InventoryService.register_exchange_operation()`.
  * **Concurrencia y Trazabilidad en Caja (`apps/cash/services.py`):**
    * Bloqueo pesimista de turno en `CashService.register_movement()`, fallback de cajero para terminales de autoservicio y etiqueta de canal `[Kiosco]` + referencia en `concept`.
  * **Integración Kiosco ↔ Caja (`transactions/kiosk_views.py`, `templates/kiosk/kiosk_home.html`, `templates/cash/*.html`):**
    * Conexión de `/kiosk/` y `/kiosk/api/transact/` al `TurnoCaja` activo, rechazo preventivo ante cajas sin turno abierto o saldo/denominaciones insuficientes con rollback atómico, y enlace directo en el tablero y detalle de turno de `/cash/`.
  * **Pruebas y VerificaciÃ³n:**
    * 6 nuevas pruebas unitarias e integración en `transactions/tests/test_scrum_137_cash_kiosk_validation.py`.
    * Suite global completa: **707/707 tests OK** sin regresiones.
* **Archivos intervenidos:**
  * `transactions/services.py`
  * `apps/cash/services.py`
  * `transactions/kiosk_views.py`
  * `templates/kiosk/kiosk_home.html`
  * `templates/cash/dashboard.html`
  * `templates/cash/shift_detail.html`
  * `transactions/tests/test_scrum_137_cash_kiosk_validation.py`
  * `docs/documentacion/SCRUM-137.md`
  * `docs/documentacion/Proyecto/RESOLUCION_TAREAS_IA.md`
  * `docs/chat_ia.md`

---

### 35. SCRUM-142: Fix del botón de confirmar en Kiosko, estabilización de MockInvoiceProvider y configuración FacturaSegura TEST

* **Objetivo:** Corregir la captura de excepciones y aislamiento transaccional durante la emisión de facturas desde Kiosco y pagos en efectivo, garantizando que `MockInvoiceProvider` devuelva el comprobante de forma inmediata sin disparar alertas de error de conexión, y parametrizar los rangos/cabeceras para el ambiente TEST de FacturaSegura.
* **Aportes y Solución con IA:**
  * **Emisión Resiliente con Savepoints (`transactions/services.py`, `transactions/kiosk_views.py`, `transactions/kude_service.py`):**
    * Implementación de `TransactionService.emit_invoice_for_transaction()`, reutilizado por `process_cash_payment()` y `KioskTransactApiView`, aislando en savepoints `transaction.atomic()` la emisión con `get_invoice_provider()` y el fallback inmediato hacia `MockInvoiceProvider` + `KudeService`.
    * Manejo estructurado de errores JSON en `KioskTransactApiView.post()` y recuperación ante colisión de CDC en `KudeService.get_or_create_invoice()`.
  * **Estabilización de Proveedores y Parametrización TEST (`apps/invoicing/`, `config/settings/base.py`, `config/settings/test.py`):**
    * Helper compartido `build_de_payload_from_transaction()` asegurando `dEst`, `dPunExp` y `dNumDoc` como cadena de 7 dígitos con ceros iniciales (con soporte de rangos configurados por entorno, ej. `001` / `003` y `0000228–0000239`).
    * Integración de `FacturaSeguraProvider.emitir_factura()` con `calcular_de` + `generar_de` en modo live y bloqueo `LiveModeDisabledError` cuando está desactivado.
  * **Parseo Seguro en Frontend (`templates/kiosk/kiosk_home.html`):**
    * Reemplazo de `res.json()` directo por `res.text()` + `JSON.parse()` para evitar confundir respuestas HTTP 403/500 con errores de conexión de red.
  * **Pruebas y Verificación:**
    * 6 nuevas pruebas unitarias e integración en `transactions/tests/test_scrum_142_kiosk_invoicing_fix.py`.
    * Suite global completa: **762/762 tests OK** sin regresiones.
* **Archivos intervenidos:**
  * `transactions/services.py`
  * `transactions/kiosk_views.py`
  * `transactions/kude_service.py`
  * `apps/invoicing/providers/mock.py`
  * `apps/invoicing/providers/facturasegura.py`
  * `apps/invoicing/services.py`
  * `config/settings/base.py`
  * `config/settings/test.py`
  * `templates/kiosk/kiosk_home.html`
  * `.env.example`
  * `transactions/tests/test_scrum_142_kiosk_invoicing_fix.py`
  * `docs/documentacion/SCRUM-142.md`
  * `docs/documentacion/Jira workflow/TAREAS.md`
  * `docs/documentacion/Proyecto/RESOLUCION_TAREAS_IA.md`
  * `docs/chat_ia.md`

---

### 36. SCRUM-143: Protocolo de contingencia fiscal y encolado de reintentos para SIFEN

* **Objetivo:** Implementar el flujo de contingencia tributaria en `apps/invoicing/` para que ante caídas o timeouts de la API real de FacturaSegura, las operaciones en efectivo se liquiden y asienten en caja sin bloqueo y la factura quede en estado `CONTINGENCIA` encolada para sincronización diferida.
* **Aportes y Solución con IA:**
  * **Modelo y Migraciones (`apps/invoicing/models.py`, `types.py`, `transactions/models.py`):**
    * Estado `CONTINGENCIA` en `FacturaElectronica.EstadoSifen`, `ElectronicInvoice.EstadoSifen` y `EstadoSifenEnum`.
    * Nuevo modelo `InvoiceRetryQueue` con estados (`PENDIENTE`, `PROCESANDO`, `SINCRONIZADA`, `AGOTADA`), `attempts`/`max_attempts`, backoff exponencial (`next_retry_at`), trazabilidad de errores y `payload_snapshot` (`iTipEmi='2'`).
  * **Servicio de Contingencia y Cola (`apps/invoicing/services.py`, `transactions/services.py`, `transactions/kude_service.py`):**
    * Implementación de `InvoiceContingencyService` (`register_contingency`, `sync_contingency_invoice`, `process_retry_queue`) con bloqueo pesimista `select_for_update()` y sincronización de `ElectronicInvoice`.
    * Integración en `TransactionService.emit_invoice_for_transaction()` para activar `CONTINGENCIA` automáticamente si falla `FacturaSeguraProvider` / modo LIVE sin revertir el asentamiento de caja ni la transacción `COMPLETADA`.
  * **Tablero Operativo, AJAX, Admin y CLI (`apps/invoicing/views.py`, `urls.py`, `admin.py`, `management/commands/sync_sifen_contingencies.py`, `templates/`):**
    * Dashboard `/invoicing/contingencia/` (`ContingencyQueueDashboardView`) y procesamiento masivo (`ContingencySyncAllView`) protegidos por RBAC (`admin`, `operator`, `cajero`) y enlazados en `templates/base.html`.
    * Comando Django `sync_sifen_contingencies`, soporte de reintento en `FacturaElectronicaSifenSyncAjaxView`, badge en `transaction_detail.html` y aviso en el modal de Kiosco (`kiosk_home.html`).
  * **Pruebas y Verificación:**
    * 4 nuevas pruebas unitarias e integración en `apps/invoicing/tests/test_scrum_143_contingency.py`.
    * Suite global completa: **766/766 tests OK** sin regresiones.
* **Archivos intervenidos:**
  * `apps/invoicing/models.py`
  * `apps/invoicing/types.py`
  * `apps/invoicing/services.py`
  * `apps/invoicing/views.py`
  * `apps/invoicing/urls.py`
  * `apps/invoicing/admin.py`
  * `apps/invoicing/migrations/0002_alter_facturaelectronica_estado_sifen_and_more.py`
  * `apps/invoicing/management/commands/sync_sifen_contingencies.py`
  * `transactions/models.py`
  * `transactions/migrations/0006_alter_electronicinvoice_estado.py`
  * `transactions/services.py`
  * `transactions/kude_service.py`
  * `transactions/kiosk_views.py`
  * `templates/invoicing/contingency_dashboard.html`
  * `templates/transactions/transaction_detail.html`
  * `templates/kiosk/kiosk_home.html`
  * `templates/base.html`
  * `apps/invoicing/tests/test_scrum_143_contingency.py`
  * `docs/documentacion/SCRUM-143.md`
  * `docs/documentacion/Jira workflow/TAREAS.md`
  * `docs/documentacion/Proyecto/RESOLUCION_TAREAS_IA.md`
  * `docs/chat_ia.md`

---

### 37. SCRUM-151: Módulo de reportes analíticos de transacciones y rentabilidad cambiaria

* **Objetivo:** Implementar el motor de inteligencia financiera y reportes analíticos en `transactions/` para calcular el volumen operado, margen de spread obtenido y comisiones por segmento de cliente con filtros temporales, de moneda y sucursal/caja, más exportación CSV/PDF y endpoint JSON para el tablero (`SCRUM-152`).
* **Aportes y Solución con IA:**
  * **Servicio Analítico y Exportación (`transactions/analytics.py`, `transactions/services.py`):**
    * Implementación de `TransactionAnalyticsService` con normalización multi-divisa a PYG mediante tasa media (`ExchangeRate`), cálculo de spread neto descontando la bonificación de `SegmentCommission`, agregación por segmento (`MIN`, `MAY`, `COR`, `VIP`), par de divisas, sucursal/caja (`CashRegister` o `Canal Online`), serie temporal diaria y evolución histórica de tasas.
    * Generadores `export_csv()` (UTF-8 con BOM) y `TransactionReportPdfGenerator` (PDF-1.4 nativo con KPIs, tablas por segmento/par y detalle de operaciones).
  * **Vistas, API JSON y Plantilla (`transactions/views.py`, `urls.py`, `templates/transactions/analytics_report.html`, `templates/base.html`, `templates/transactions/transaction_list.html`):**
    * Controladores protegidos con RBAC (`admin`, `operator`): `TransactionAnalyticsReportView`, `TransactionAnalyticsExportCsvView`, `TransactionAnalyticsExportPdfView` y `TransactionAnalyticsApiView` (`/transactions/api/analytics/`).
    * Enlace en el sidebar (`📊 Reportes Analíticos`) y acceso directo en el listado de transacciones.
  * **Pruebas y Verificación:**
    * 4 nuevas pruebas unitarias e integración en `transactions/tests/test_scrum_151_analytics.py`.
    * Suite global completa: **770/770 tests OK** y build HTML de Sphinx con `transactions.analytics` exitoso.
* **Archivos intervenidos:**
  * `transactions/analytics.py`
  * `transactions/services.py`
  * `transactions/views.py`
  * `transactions/urls.py`
  * `templates/transactions/analytics_report.html`
  * `templates/base.html`
  * `templates/transactions/transaction_list.html`
  * `transactions/tests/test_scrum_151_analytics.py`
  * `docs/sphinx/source/transactions.rst`
  * `docs/documentacion/SCRUM-151.md`
  * `docs/documentacion/Jira workflow/TAREAS.md`
  * `docs/documentacion/Proyecto/RESOLUCION_TAREAS_IA.md`
  * `docs/chat_ia.md`

---

### 38. SCRUM-152: Tablero interactivo de control de ganancias y evolución de tasas

* **Objetivo:** Implementar el tablero gerencial interactivo en `templates/transactions/dashboard_profits.html` con gráficos Chart.js responsivos de tendencias de volumen, márgenes por spread, comisiones, utilidades netas y evolución histórica de cotizaciones.
* **Aportes y Solución con IA:**
  * **Backend y Vista (`transactions/analytics.py`, `transactions/views.py`, `transactions/urls.py`):**
    * Extensión de `TransactionAnalyticsService` con el parámetro `rate_pair` y listado `available_rate_pairs` para filtrar la serie histórica `rate_evolution`.
    * Creación de `ProfitDashboardView` (`/transactions/dashboard/profits/`) protegida con RBAC (`admin`, `operator`) e hidratación inicial segura vía `json_script`.
  * **Frontend Chart.js Responsivo (`templates/transactions/dashboard_profits.html`, `templates/base.html`, `templates/transactions/analytics_report.html`):**
    * Diseño de 4 KPIs dinámicos y 5 gráficos interactivos en Chart.js v4.4.7: tendencia diaria de utilidades (`Spread + Comisiones` y utilidad neta), volumen operado diario, evolución histórica de compra/venta/spread, distribución por segmento (`MIN/MAY/COR/VIP`) y rentabilidad por sucursal/caja/canal.
    * Filtros reactivos por AJAX contra `/transactions/api/analytics/` sin recarga completa y sincronización de exportación `CSV` / `PDF`.
    * Enlace integrado en el sidebar (`📈 Tablero de Ganancias`) y enlace bidireccional con `analytics_report.html`.
  * **Pruebas y Verificación:**
    * 3 nuevas pruebas automatizadas en `transactions/tests/test_scrum_152_dashboard_profits.py`.
    * Suite global completa: **862/862 tests OK** y build Sphinx HTML sin errores.
* **Archivos intervenidos:**
  * `transactions/analytics.py`
  * `transactions/views.py`
  * `transactions/urls.py`
  * `templates/transactions/dashboard_profits.html`
  * `templates/transactions/analytics_report.html`
  * `templates/base.html`
  * `transactions/tests/test_scrum_152_dashboard_profits.py`
  * `docs/documentacion/SCRUM-152.md`
  * `docs/documentacion/Jira workflow/TAREAS.md`
  * `docs/documentacion/Proyecto/RESOLUCION_TAREAS_IA.md`
  * `docs/chat_ia.md`
