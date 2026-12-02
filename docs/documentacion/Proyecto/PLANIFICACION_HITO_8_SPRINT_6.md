# PLANIFICACIÓN Y ASIGNACIÓN DE TRABAJO - HITO 8 (SPRINT 6)
## Proyecto: Global Exchange (Casa de Cambio Digital) - IS2 / FP-UNA
**Equipo:** Equipo 08  
**Integrantes:** Mauricio González, Pablo Elizeche, Armando Machuca, Felipe Rivas  
**Versión de Release objetivo:** `v0.6.0-sprint6` (Cierre Final `v1.0.0`)  

---

## 1. DEFINICIÓN CONCEPTUAL Y ARQUITECTÓNICA: LÍMITES Y FUNCIONES (KIOSKO VS. CAJA)

### 1.1. Portal Web del Cliente (Online / Autoservicio Remoto)
* **Canal:** Acceso web desde computadora o celular personal del cliente.
* **Medios de Pago Permitidos:** Exclusivamente **instrumentos bancarios y digitales** (Transferencia SIPAP, Tarjetas de Débito/Crédito vía Stripe, Billeteras Digitales).
* **Regla de Negocio Estricta:** En la confirmación de la orden online, el cliente **NO puede seleccionar "Efectivo" como medio de pago origen**. No existe mecanismo para recibir dinero físico a través de un navegador personal. Si el cliente desea operar con dinero en efectivo, el sistema le indica acudir a una sucursal física o a un tótem/kiosko de autoservicio.

### 1.2. Módulo Kiosko (`transactions/kiosk`)
* **Canal:** Pantalla táctil de autoservicio (tótem presencial) o terminal rápida de mostrador utilizada por el cajero.
* **Funciones:**
  1. **Dinamismo Multidivisa Completo:** El usuario puede seleccionar a placer cualquier divisa a entregar ($X$) y cualquier divisa a recibir ($Y$), pudiendo permutar o alternar el par (ej. PYG $\rightarrow$ USD, USD $\rightarrow$ PYG, BRL $\rightarrow$ PYG, EUR $\rightarrow$ USD, etc.) con cálculo instantáneo de la tasa base, spread, comisión de segmento y monto neto.
  2. **Identificación y Trazabilidad Compartida:** El cliente se identifica por RUC o Cédula de Identidad. Si posee un usuario registrado en el sistema, la transacción se vincula automáticamente tanto a la ficha del `Customer` como al `User` asociado. Así, la operación es visible en "Mis Operaciones" del usuario web y en el historial comercial del cliente.
  3. **Operación en Efectivo (Doble Flujo):**
     * **Modo Tótem (Autoservicio):** Simulación de validador receptor de billetes y dispensador físico con control de stock de la terminal.
     * **Modo Mostrador (Cajero):** El cajero atiende al cliente registrando la operación en la interfaz ágil de Kiosko; el cobro en efectivo ingresa directamente al `TurnoCaja` del cajero y la entrega del cambio o divisa comprada egresa del mismo turno.
  4. **Emisión de Comprobante:** Generación inmediata del comprobante fiscal (Factura Electrónica con CDC / KuDE PDF) y ticket con código QR.

### 1.3. Módulo de Caja (`apps/cash`)
* **Canal:** Módulo interno de tesorería y gestión física de valores para el Cajero y el Operador/Administrador.
* **No es un cotizador de mostrador:** Es el libro de control contable, custodia física y trazabilidad de valores.
* **Funciones:**
  1. **Apertura de Turno con Declaración Multidivisa:** El cajero declara el saldo inicial que encuentra físicamente por cada divisa (PYG, USD, etc.) desglosado por denominaciones de billetes.
  2. **Validación de Descuadres al Abrir:** El sistema compara el saldo declarado con el saldo de cierre del turno anterior de esa misma caja física. Si existe diferencia, exige registrar un **Ajuste de Caja de Apertura** con motivo formal y constancia justificada.
  3. **Control y Validación Caja $\leftrightarrow$ Transacción:** Antes de que el Kiosko confirme una entrega de divisas en efectivo, la caja valida que el turno activo posea suficiente saldo y billetes físicos para dispensar el monto. Si no hay saldo, bloquea la operación preventivamente.
  4. **Trazabilidad de Movimientos:** Cada orden de cambio liquidada en efectivo impacta automáticamente generando un `MovimientoCaja` de INGRESO (moneda recibida) y otro de EGRESO (moneda entregada).
  5. **Arqueo y Cierre de Turno:**
     * **Arqueo Automático:** Cálculo en tiempo real del saldo teórico del sistema ($SaldoInicial + Ingresos - Egresos + Ajustes$).
     * **Arqueo Manual (Ciego):** En el cierre, el cajero cuenta físicamente los billetes y los declara sin conocer la cifra esperada.
     * **Conciliación:** El sistema calcula sobrantes o faltantes, genera el comprobante de cierre de turno y bloquea la caja para nuevas operaciones hasta su reapertura.

```
+----------------------------------------------------------------------------------------------------+
|                                    MATRIZ DE LÍMITES Y FUNCIONES                                   |
+----------------------+--------------------+--------------------------------+-----------------------+
| Módulo / Interfaz    | Rol Principal      | Medios de Pago Permitidos      | Impacto en Caja       |
+----------------------+--------------------+--------------------------------+-----------------------+
| Portal Web Cliente   | Cliente (Online)   | SIPAP, Stripe, Billeteras.     | Ninguno (Liquidación  |
|                      |                    | PROHIBIDO: Efectivo origen.    | bancaria directa).    |
+----------------------+--------------------+--------------------------------+-----------------------+
| Kiosko Autoservicio  | Cliente Presencial | Efectivo (Validador/           | Caja Kiosko (Tótem).  |
|                      |                    | Dispensador Simulado).         |                       |
+----------------------+--------------------+--------------------------------+-----------------------+
| Kiosko Mostrador     | Cajero Operativo   | Efectivo (Cobro/Pago en mano). | Turno activo del      |
|                      |                    |                                | Cajero en sucursal.   |
+----------------------+--------------------+--------------------------------+-----------------------+
| Módulo Caja (Admin)  | Cajero / Tesorero  | N/A (Custodia de fondos,       | Libro contable,       |
|                      |                    | arqueos, ajustes y remesas).   | bóveda e inventario.  |
+----------------------+--------------------+--------------------------------+-----------------------+
```

---

## 2. ANÁLISIS DE CONTINGENCIAS POST-CONFIRMACIÓN: "¿QUÉ PASA SI...?"

Al registrar operaciones presenciales de cambio en efectivo y emitir facturación electrónica, el sistema debe contemplar escenarios de fallo con protocolos estrictos:

1. **¿Qué pasa si el cliente entrega el dinero pero la emisión de la Factura Electrónica falla (error de conexión SIFEN)?**
   * **Principio:** *Jamás se cancela ni se pierde una transacción en la que ya se recibió dinero físico.*
   * **Protocolo:** La transacción cambia a estado `COMPLETADA`. El ingreso del efectivo queda firme en el `TurnoCaja`. La factura electrónica se guarda en estado `CONTINGENCIA_PENDIENTE_ENVIO` (conforme a la normativa tributaria de la DNIT/SIFEN) para sincronizarse asíncronamente en segundo plano. Se imprime un ticket de contingencia fiscal con el código de transacción.
2. **¿Qué pasa si la factura se emite exitosamente pero la caja no tiene cambio o falla el dispensador de billetes?**
   * **Prevención:** El sistema efectúa un **pre-check de saldo físico** antes de autorizar el cobro.
   * **Protocolo de Reversa:** Si ocurre una falla en el dispensador posterior a la facturación, se ejecuta una reversa atómica:
     * La transacción pasa a estado `CANCELADA_POR_FALLA_DISPENSA`.
     * Se genera un `MovimientoCaja` de egreso compensatorio (devolución del dinero al cliente).
     * Se emite automáticamente la solicitud de anulación o Nota de Crédito en Facturación Electrónica.
3. **¿Qué pasa si la sesión de Kiosko expira por inactividad durante la operación?**
   * Si no se ha ingresado dinero, a los 5 minutos la orden caduca por timeout y libera la cotización congelada.
   * Si ya se registró el ingreso de billetes, la pantalla se bloquea por seguridad y emite un **Ticket de Rescate con QR** para que el cajero en ventanilla realice la devolución o liquidación manual en su turno de caja.

---

## 3. DISTRIBUCIÓN GENERAL DE ROLES Y ASIGNACIONES EN EL EQUIPO

* **Mauricio González (Arquitectura de Integración & Facturación Resiliente):**
  * Orquestación atómica Kiosko $\leftrightarrow$ Caja y validación transaccional de saldo.
  * Resolución del error de conexión en Facturación Electrónica (MockInvoiceProvider desacoplado y contingencias SIFEN).
  * Reportes financieros de transacciones, margen de ganancia por spread/comisiones y Dashboard gerencial (Alcance Hito 8).
* **Pablo Elizeche (Módulo de Caja, Turnos y Tesorería):**
  * Apertura de turno con especificación de montos por divisa y desglose de billetes.
  * Detección de descuadres respecto al turno anterior y módulo de **Ajustes de Caja con Constancia**.
  * Arqueo automático (saldo teórico) y arqueo manual ciego para el cierre definitivo de turnos.
  * Suite de pruebas unitarias de caja y arqueos.
* **Armando Machuca (Kiosko Multidivisa, UX Presencial, Clientes & Manual de Usuario):**
  * Kiosko interactivo con selección dinámica bidireccional de pares de divisas ($X \rightarrow Y$ y viceversa).
  * Conexión directa del Kiosko con el turno activo de la caja de atención.
  * Regla de negocio en portal web: Prohibición de pago en efectivo para clientes online.
  * Trazabilidad unificada: Reflejo de transacciones de Kiosko en el historial del cliente y del usuario asociado.
  * Visibilidad del acceso al Kiosko en el portal del cliente y fix del botón de eliminación de clientes.
  * **Diseño y estructuración del Manual de Usuario completo del sistema dividido por módulos y por roles.**
* **Felipe Rivas (DevOps, Base de Datos, Frontend Navbar & Documentación):**
  * Scripts de despliegue automático dev y prod (`docker/deploy_dev` y `docker/deploy_prod`) con healthchecks.
  * Sistema de Backup y Restore automatizado de bases de datos PostgreSQL y Keycloak (`backup_db` / `restore_db`).
  * Comando de seeding completo (`seed_data`): Catálogo de cajas, turnos iniciales, divisas, cajeros y clientes.
  * Rediseño del Navbar a Sidebar Vertical Lateral (moderno, responsive y organizado por roles).
  * Normalización del formateo numérico (puntos para miles y comas para decimales) en el 100% de las vistas y limpieza visual.
  * Documentación técnica en Sphinx, Informe Final de Proyecto (INF) y release Git Tag `v0.6.0-sprint6`.

---

## 4. BACKLOG DE HISTORIAS Y TAREAS JIRA - HITO 8 (SPRINT 6)

### EPIC SCRUM-128: Estabilización Integral, Integración Kiosko-Caja, Reportes Financieros, DevOps y Cierre de Proyecto
*Descripción:* Culminación del sistema Global Exchange abarcando la articulación profunda entre Kiosko y Caja física, dinamismo multidivisa, resiliencia en facturación electrónica, automatización DevOps con backups, rediseño del navbar lateral, manual de usuario por roles/módulos, tablero de ganancias y generación del informe final del proyecto según la guía didáctica de IS2.

---

### HISTORIA SCRUM-129: Integración Arquitectónica y Transaccional Kiosko - Caja
*Descripción:* Como cajero u operador, quiero que las operaciones de cambio realizadas en el Kiosko impacten directamente en el turno de caja activo, con validación de existencia de saldo físico y soporte multidivisa dinámico, para garantizar una contabilidad exacta del efectivo.
*Criterios de Aceptación:*
- El par de divisas en Kiosko es 100% dinámico (permite cambiar a placer origen y destino).
- La orden en Kiosko asienta el cobro (ingreso) y la entrega (egreso) en el `TurnoCaja` correspondiente.
- Si la caja no posee saldo suficiente en la divisa a entregar, el sistema bloquea la operación preventivamente.
- La operación registrada en Kiosko se refleja tanto en el historial del cliente como en el historial del usuario asociado.

#### Tareas Técnicas de la Historia:
* **SCRUM-136: Selector dinámico multidivisa y cotización cruzada en Kiosko.**
  * *Asignado a:* Armando Machuca | *Puntos:* 3 SP | *Estado:* Por Hacer
  * *Descripción:* Modificar `transactions/kiosk_views.py` y `templates/transactions/kiosk/` para permitir seleccionar cualquier divisa origen y destino dinámicamente con actualización reactiva de tasas y montos en tiempo real.
* **SCRUM-137: Servicio de validación de saldo en caja y asentamiento atómico de movimientos.**
  * *Asignado a:* Mauricio González | *Puntos:* 5 SP | *Estado:* Por Hacer
  * *Descripción:* Extender `transactions/services.py` para consultar la disponibilidad de saldo y denominaciones en el `TurnoCaja` antes de procesar el pago. Generar atómicamente el `MovimientoCaja` de ingreso (moneda entregada por cliente) y egreso (moneda dispensada).
* **SCRUM-138: Vinculación y visualización compartida de transacciones entre Usuario y Cliente.**
  * *Asignado a:* Armando Machuca | *Puntos:* 3 SP | *Estado:* Por Hacer
  * *Descripción:* Ajustar `transactions/kiosk_views.py` para que al identificar al cliente por RUC/CI se detecte su relación en `CustomerUserAssignment` y se popule `transaction.user`, permitiendo ver la orden en `transaction_list.html` tanto por el usuario autenticado como por operadores.

---

### HISTORIA SCRUM-130: Gestión Avanzada de Caja: Apertura con Desglose, Ajustes y Cierre de Turnos
*Descripción:* Como cajero y tesorero, quiero declarar el monto por divisa al abrir la caja, justificar diferencias con el cierre anterior mediante ajustes con constancia, y realizar el arqueo automático y manual para el cierre de turno, para asegurar una auditoría física impecable.
*Criterios de Aceptación:*
- Formulario de apertura de turno solicita montos desglosados por divisa física.
- Detección de discrepancias con el turno anterior con registro obligatorio de "Ajuste de Caja".
- Vista de estado de caja muestra arqueo automático (teórico) en tiempo real.
- Interfaz de arqueo manual ciego para el cierre de turno y cálculo de sobrante/faltante con emisión de acta.

#### Tareas Técnicas de la Historia:
* **SCRUM-139: Apertura de turno multidivisa con validación de descuadre y ajuste de apertura.**
  * *Asignado a:* Pablo Elizeche | *Puntos:* 5 SP | *Estado:* Por Hacer
  * *Descripción:* Implementar en `apps/cash/views.py` y `forms.py` la apertura con desglose de billetes por divisa, comparación automática contra el saldo final del turno previo de la caja y creación del modelo `AjusteCaja` con motivo formal si hay discrepancia.
* **SCRUM-140: Interfaz de arqueo automático en vivo y arqueo manual ciego para cierre de turnos.**
  * *Asignado a:* Pablo Elizeche | *Puntos:* 5 SP | *Estado:* Por Hacer
  * *Descripción:* Construir la vista de arqueo teórico en tiempo real (`cash_shift_status.html`) y la pantalla de cierre de turno con conteo ciego de billetes (`cash_shift_close.html`), determinando automáticamente diferencias de caja y bloqueando el turno a estado `CERRADO`.
* **SCRUM-141: Generación y exportación de Comprobante / Acta de Cierre de Caja.**
  * *Asignado a:* Pablo Elizeche | *Puntos:* 3 SP | *Estado:* Por Hacer
  * *Descripción:* Diseñar la plantilla imprimible del acta de arqueo y cierre de turno conteniendo saldo inicial, volumen total de ingresos/egresos por divisa, ajustes registrados, saldos declarados y firmas de cajero y tesorería.

---

### HISTORIA SCRUM-131: Resiliencia en Facturación Electrónica Kiosko y Contingencias SIFEN
*Descripción:* Como usuario del sistema, quiero que al confirmar una operación en Kiosko no aparezcan errores de conexión con SIFEN y que el sistema maneje contingencias fiscales sin trabar el flujo de efectivo, para garantizar alta disponibilidad operativa.
*Criterios de Aceptación:*
- Subsanar el error "Ocurrió un error de conexión al emitir la factura electrónica" en Kiosko.
- En desarrollo y pruebas, `MockInvoiceProvider` opera de forma 100% autónoma generando CDC y KuDE válidos sin depender de internet.
- En caso de indisponibilidad del servicio externo de facturación, la operación en efectivo concluye con éxito marcando la factura en estado de contingencia.

#### Tareas Técnicas de la Historia:
* **SCRUM-142: Fix del botón de confirmar en Kiosko y estabilización de MockInvoiceProvider.**
  * *Asignado a:* Mauricio González | *Puntos:* 3 SP | *Estado:* Por Hacer
  * *Descripción:* Corregir en `transactions/kiosk_views.py` y `transactions/services.py` la captura de excepciones durante la emisión de factura, garantizando que el proveedor simulado devuelva inmediatamente el comprobante sin disparar alertas de error de conexión.
* **SCRUM-143: Protocolo de contingencia fiscal y encolado de reintentos para SIFEN.**
  * *Asignado a:* Mauricio González | *Puntos:* 4 SP | *Estado:* Por Hacer
  * *Descripción:* Diseñar el flujo de contingencia tributaria en `apps/invoicing/` de modo que si la API real de Factura Segura no responde, la transacción se liquide en efectivo, se asiente en caja y la factura quede en estado `CONTINGENCIA` para su posterior sincronización.

---

### HISTORIA SCRUM-132: Rediseño de Experiencia de Usuario: Sidebar Vertical, Fixes y Formateo
*Descripción:* Como usuario de la plataforma, quiero contar con una barra de navegación vertical en el lateral izquierdo, visualizar montos con separadores de miles y decimales estandarizados, y disponer de una interfaz limpia y sin errores de borrado de clientes.
*Criterios de Aceptación:*
- La barra de navegación superior horizontal se reemplaza por un Sidebar Vertical lateral responsive.
- El cliente en el portal web no puede seleccionar efectivo como medio de pago origen.
- Se corrige el botón de eliminación de clientes evitando fallos por registros relacionados (baja lógica).
- El 100% de los montos exhiben formato con puntos para miles y comas para decimales con precisión por divisa.

#### Tareas Técnicas de la Historia:
* **SCRUM-144: Implementación de Navbar Lateral Vertical (Sidebar) dinámico y colapsable.**
  * *Asignado a:* Felipe Rivas | *Puntos:* 5 SP | *Estado:* Por Hacer
  * *Descripción:* Refactorizar `templates/base.html` y hojas de estilo CSS para transformar el menú horizontal en un Sidebar lateral fijo/desplegable en el costado izquierdo, organizando los módulos de Operaciones, Caja, Kiosko, Cotizaciones, Clientes y Reportes según roles.
* **SCRUM-145: Restricción de efectivo en órdenes web y visibilidad clara de Kiosko para clientes.**
  * *Asignado a:* Armando Machuca | *Puntos:* 2 SP | *Estado:* Por Hacer
  * *Descripción:* Modificar `payments/forms.py` y vistas de transacciones web para excluir el método de pago en efectivo cuando el cliente opera online, añadiendo en el menú del cliente un banner o acceso al "Kiosko Presencial".
* **SCRUM-146: Fix del botón eliminar cliente con confirmación y baja lógica segura.**
  * *Asignado a:* Armando Machuca | *Puntos:* 2 SP | *Estado:* Por Hacer
  * *Descripción:* Reparar la vista `customer_delete` en `customers/views.py` y su modal de confirmación en frontend para ejecutar inactivación lógica (`is_active=False`) si existen transacciones o cuentas vinculadas, evitando excepciones de clave foránea.
* **SCRUM-147: Estandarización de formato numérico de montos y limpieza de plantillas.**
  * *Asignado a:* Felipe Rivas | *Puntos:* 3 SP | *Estado:* Por Hacer
  * *Descripción:* Auditar y aplicar los filtros `format_currency` y utilitarios JS en todas las plantillas del sistema para asegurar que PYG se muestre sin decimales con puntos de miles y USD/EUR/BRL con 2 decimales y comas. Limpiar textos provisionales y elementos innecesarios en vistas.

---

### HISTORIA SCRUM-133: Infraestructura DevOps: Scripts de Deploy y Sistema de Backups de BD
*Descripción:* Como equipo de desarrollo y evaluadores de cátedra, queremos disponer de scripts automatizados de build y deploy para entornos dev y prod, acompañados de utilitarios de backup y restore de bases de datos, para unificar ambientes de trabajo con un solo comando.
*Criterios de Aceptación:*
- Scripts `docker/deploy_dev.sh` y `.ps1` funcionales con build, migraciones, seeding y healthchecks.
- Scripts `docker/deploy_prod.sh` optimizados para producción.
- Scripts de backup (`backup_db.sh`/`.ps1`) y restauración (`restore_db.sh`/`.ps1`) para PostgreSQL y Keycloak.
- Comando `seed_data` enriquecido con cajas, turnos, divisas, cajeros y clientes.

#### Tareas Técnicas de la Historia:
* **SCRUM-148: Script de despliegue y build de Docker para desarrollo y producción.**
  * *Asignado a:* Felipe Rivas | *Puntos:* 4 SP | *Estado:* Por Hacer
  * *Descripción:* Elaborar y validar los scripts multiplataforma (Bash y PowerShell) en `docker/` para automatizar el ciclo de vida de los contenedores de Django, PostgreSQL, Keycloak y Mailpit con validación de estado operativo.
* **SCRUM-149: Scripts de Backup y Restore unificado de bases de datos PostgreSQL y Keycloak.**
  * *Asignado a:* Felipe Rivas | *Puntos:* 4 SP | *Estado:* Por Hacer
  * *Descripción:* Crear herramientas automatizadas de volcado (`pg_dump`) y carga (`psql`) en la carpeta `docker/` para permitir exportar e importar instantáneamente los datos de prueba entre desarrolladores y para la entrega a los docentes.
* **SCRUM-150: Enriquecimiento de datos semilla (seed_data) para cajas, turnos y usuarios.**
  * *Asignado a:* Felipe Rivas | *Puntos:* 3 SP | *Estado:* Por Hacer
  * *Descripción:* Actualizar `customers/management/commands/seed_data.py` para precargar de forma idempotente las cajas de sucursal y tótem, turnos con saldos en múltiples divisas, usuarios con rol cajero y clientes con medios de pago completos.

---

### HISTORIA SCRUM-134: Inteligencia Financiera: Reportes de Transacciones y Tablero de Ganancias
*Descripción:* Como administrador y operador financiero, quiero consultar un tablero de control con gráficos de ganancias obtenidas por spread y comisiones, y exportar reportes detallados de operaciones, para cumplir con el alcance funcional exigido en el Hito 8 de la cátedra.
*Criterios de Aceptación:*
- Tablero de control con KPIs de volumen transaccionado, ganancia bruta por spread y comisiones netas.
- Gráficos interactivos de evolución histórica de cotizaciones y márgenes de ganancia (Chart.js).
- Filtros por rango de fechas, moneda y sucursal/caja con opción de exportación a CSV/PDF.

#### Tareas Técnicas de la Historia:
* **SCRUM-151: Módulo de reportes analíticos de transacciones y rentabilidad cambiaria.**
  * *Asignado a:* Mauricio González | *Puntos:* 4 SP | *Estado:* Por Hacer
  * *Descripción:* Desarrollar en `apps/transactions/` las vistas y consultas agregadas para calcular el volumen operado, margen de spread obtenido y comisiones por segmento con filtros temporales.
* **SCRUM-152: Tablero interactivo de control de ganancias y evolución de tasas.**
  * *Asignado a:* Mauricio González | *Puntos:* 4 SP | *Estado:* Por Hacer
  * *Descripción:* Diseñar en frontend (`templates/transactions/dashboard_profits.html`) el dashboard con gráficos de tendencias de volumen y utilidades netas integrando Chart.js responsivo.

---

### HISTORIA SCRUM-135: Calidad, Manual de Usuario, Documentación Sphinx, Informe Final (INF) y Tag de Cierre
*Descripción:* Como equipo de ingeniería, queremos compilar la documentación técnica en Sphinx con 0 errores, elaborar el Manual de Usuario integral estructurado por módulos y roles, redactar el Informe Final de Proyecto según la guía IS2 y etiquetar el release en Git.
*Criterios de Aceptación:*
- Suite de pruebas unitarias PyUnit pasando al 100% con mocks.
- Manual de usuario completo estructurado por roles (`admin`, `operator`, `cajero`, `user`) y por módulos con flujos paso a paso.
- Documentación técnica compilada con Sphinx sin errores ni advertencias.
- Redacción del Informe Final de Proyecto (INF) estructurado en Carátula, Introducción, Perfiles, Proceso, Mejoras y Lecciones.
- Etiquetado formal con Git Tag `v0.6.0-sprint6` en la rama principal.

#### Tareas Técnicas de la Historia:
* **SCRUM-153: Suite integral de pruebas unitarias automatizadas con mocks para el Sprint 6.**
  * *Asignado a:* Pablo Elizeche | *Puntos:* 4 SP | *Estado:* Por Hacer
  * *Descripción:* Elaborar tests unitarios para los nuevos flujos de apertura de turnos con ajustes, arqueo manual/ciego, validación de caja en Kiosko y cálculo de ganancias.
* **SCRUM-154: Redacción del Informe Final del Proyecto (INF) y compilación Sphinx.**
  * *Asignado a:* Felipe Rivas | *Puntos:* 5 SP | *Estado:* Por Hacer
  * *Descripción:* Redactar el documento formal del Informe Final según los 6 puntos exigidos en la guía didáctica de IS2, actualizar docstrings en código fuente, compilar el sitio HTML de Sphinx y registrar la bitácora en `docs/chat_ia.md`.
* **SCRUM-155: Integración Git Flow y generación del Release Tag v0.6.0-sprint6.**
  * *Asignado a:* Mauricio González | *Puntos:* 2 SP | *Estado:* Por Hacer
  * *Descripción:* Realizar el merge de todas las ramas `feature/SCRUM-XXX` a `develop`, integrar a `main` y generar el Git Tag anotado `v0.6.0-sprint6` (con opción a `v1.0.0` para entrega final de cátedra).
* **SCRUM-156: Diseño y elaboración del Manual de Usuario del Sistema por Módulos y Roles.**
  * *Asignado a:* Armando Machuca | *Puntos:* 4 SP | *Estado:* Por Hacer
  * *Descripción:* Estructurar y redactar la guía integral de usuario para el portal web de Global Exchange (`docs/documentacion/MANUAL_DE_USUARIO.md`). Debe incluir: matriz de permisos RBAC por rol (`admin`, `operator`, `cajero`, `user`/cliente), flujos operativos paso a paso (apertura/cierre de turnos de caja, arqueo ciego, cotización y compra/venta multidivisa en kiosko, pagos digitales Stripe/SIPAP, consulta de facturas electrónicas y KuDE), diagramas visuales y sección de solución de contingencias frecuentes.

---

## 5. TABLA RESUMEN DE ASIGNACIÓN DE TAREAS Y ESTIMACIÓN

| Ticket Jira | Título de la Tarea / Entregable | Integrante Asignado | Story Points | Dependencia / Bloquea |
| :--- | :--- | :--- | :---: | :--- |
| **SCRUM-136** | Selector dinámico multidivisa en Kiosko ($X \rightarrow Y$) | Armando Machuca | 3 SP | Bloquea SCRUM-137 |
| **SCRUM-137** | Validación de saldo en caja y asiento atómico de movimientos | Mauricio González | 5 SP | Bloquea SCRUM-142 |
| **SCRUM-138** | Vinculación y trazabilidad de orden Kiosko Usuario $\leftrightarrow$ Cliente | Armando Machuca | 3 SP | Bloquea SCRUM-151 |
| **SCRUM-139** | Apertura de turno con desglose y ajustes de caja por descuadre | Pablo Elizeche | 5 SP | Bloquea SCRUM-140 |
| **SCRUM-140** | Arqueo automático (vivo) y arqueo manual ciego para cierre de turnos | Pablo Elizeche | 5 SP | Bloquea SCRUM-141 |
| **SCRUM-141** | Comprobante / Acta imprimible de cierre y auditoría de turno | Pablo Elizeche | 3 SP | Bloquea SCRUM-153 |
| **SCRUM-142** | Fix del botón confirmar en Kiosko y MockInvoiceProvider autónomo | Mauricio González | 3 SP | Bloquea SCRUM-143 |
| **SCRUM-143** | Protocolo de contingencia fiscal ante fallas externas de SIFEN | Mauricio González | 4 SP | Bloquea SCRUM-151 |
| **SCRUM-144** | Rediseño de Navbar principal a Sidebar Lateral Vertical | Felipe Rivas | 5 SP | Bloquea SCRUM-147 |
| **SCRUM-145** | Prohibición de efectivo en web y botón de acceso a Kiosko presencial | Armando Machuca | 2 SP | Bloquea SCRUM-147 |
| **SCRUM-146** | Fix de botón eliminar cliente con baja lógica y modal seguro | Armando Machuca | 2 SP | Bloquea SCRUM-147 |
| **SCRUM-147** | Estandarización de formato numérico (puntos/comas) y limpieza de vistas | Felipe Rivas | 3 SP | Bloquea SCRUM-154 |
| **SCRUM-148** | Scripts de build y deploy Docker para Dev y Prod con healthcheck | Felipe Rivas | 4 SP | Bloquea SCRUM-149 |
| **SCRUM-149** | Scripts de Backup y Restore unificados de BD PostgreSQL y Keycloak | Felipe Rivas | 4 SP | Bloquea SCRUM-150 |
| **SCRUM-150** | Enriquecimiento de comando seed_data (cajas, turnos, usuarios, divisas) | Felipe Rivas | 3 SP | Bloquea SCRUM-153 |
| **SCRUM-151** | Módulo de reportes analíticos de operaciones y margen de spread | Mauricio González | 4 SP | Bloquea SCRUM-152 |
| **SCRUM-152** | Tablero de control de ganancias y gráficos de evolución de tasas | Mauricio González | 4 SP | Bloquea SCRUM-154 |
| **SCRUM-153** | Suite de pruebas unitarias automatizadas con mocks (Caja y Kiosko) | Pablo Elizeche | 4 SP | Bloquea SCRUM-154 |
| **SCRUM-154** | Redacción del Informe Final (INF), Sphinx y bitácora IA | Felipe Rivas | 5 SP | Bloquea SCRUM-155 |
| **SCRUM-155** | Integración final Git Flow y etiquetado Release Tag v0.6.0-sprint6 | Mauricio González | 2 SP | Hito 8 Culminado |
| **SCRUM-156** | Diseño y elaboración del Manual de Usuario por Módulos y Roles | Armando Machuca | 4 SP | Bloquea SCRUM-154 |

### Balance de Carga por Integrante:
* **Mauricio González:** 22 SP (Orquestación Kiosko-Caja, Fix de Facturación Electrónica, Reportes de Ganancias y Release).
* **Pablo Elizeche:** 17 SP (Apertura y Cierre de Turnos, Arqueos Automático y Manual, Ajustes con Constancia y Suite de Tests).
* **Armando Machuca:** 14 SP (Kiosko Multidivisa, Trazabilidad Usuario-Cliente, Reglas de Efectivo Web, Fix Eliminar Cliente y **Manual de Usuario**).
* **Felipe Rivas:** 24 SP (DevOps Deploy y Backups de BD, Seeding, Sidebar Vertical, Formato Numérico, Sphinx e Informe Final INF).
* **Total del Sprint 6:** **77 Story Points** distribuidos en 21 tareas técnicas de alta precisión.
