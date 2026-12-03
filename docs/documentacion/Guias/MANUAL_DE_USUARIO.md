# Manual de Usuario — Global Exchange

**Casa de Cambio Digital · Portal web, Caja y Kiosko**
Versión 1.0 · Sprint 6 (SCRUM-156) · Diciembre 2026

---

## Índice

1. [Introducción](#1-introducción)
2. [Acceso al sistema](#2-acceso-al-sistema)
3. [Roles y matriz de permisos (RBAC)](#3-roles-y-matriz-de-permisos-rbac)
4. [Navegación general](#4-navegación-general)
5. [Módulo Caja: turnos, movimientos y arqueo ciego](#5-módulo-caja-turnos-movimientos-y-arqueo-ciego)
6. [Módulo Kiosko: compra/venta multidivisa presencial](#6-módulo-kiosko-compraventa-multidivisa-presencial)
7. [Operaciones web y pagos digitales (Stripe / SIPAP)](#7-operaciones-web-y-pagos-digitales-stripe--sipap)
8. [Facturación electrónica y KuDE](#8-facturación-electrónica-y-kude)
9. [Cotizaciones, comisiones, límites y alertas](#9-cotizaciones-comisiones-límites-y-alertas)
10. [Clientes y medios de pago](#10-clientes-y-medios-de-pago)
11. [Reportes analíticos](#11-reportes-analíticos)
12. [Administración](#12-administración)
13. [Solución de contingencias frecuentes](#13-solución-de-contingencias-frecuentes)
14. [Glosario](#14-glosario)

---

## 1. Introducción

Global Exchange es el sistema de gestión de una casa de cambios con tres canales de atención:

| Canal | Quién lo usa | Qué resuelve |
|---|---|---|
| **Portal web** | Clientes, operadores y administradores | Cotizar, registrar operaciones, pagar con tarjeta (Stripe) o transferencia (SIPAP), consultar facturas. |
| **Caja presencial** | Cajeros y supervisión | Apertura y cierre de turnos, movimientos de efectivo, arqueo ciego y acta de cierre. |
| **Kiosko (tótem)** | Clientes en sucursal | Compra/venta de divisas en efectivo con factura electrónica inmediata. |

Este manual describe cada módulo según el rol del usuario. Los nombres de botones y pantallas se citan tal como aparecen en el sistema.

> **Datos de prueba.** En entornos de desarrollo, `python manage.py seed_data` carga los usuarios `admin`, `operador`, `cajero_turno`, `cliente_minorista`, `cliente_vip`, `cliente_corporativo` y `cliente_mayorista` (contraseña unificada en [GUIA_DE_PRUEBAS.md](../GUIA_DE_PRUEBAS.md)).

---

## 2. Acceso al sistema

### 2.1 Inicio de sesión (SSO con Keycloak)

1. Ingrese a la página principal y presione **Iniciar Sesión**.
2. El sistema lo redirige al portal de identidad (Keycloak). Ingrese usuario y contraseña.
3. Si tiene activado el segundo factor (2FA), ingrese el código de su aplicación autenticadora.
4. Al volver al portal, verá su nombre y rol en la barra superior.

```mermaid
sequenceDiagram
    actor U as Usuario
    participant GE as Global Exchange
    participant KC as Keycloak (SSO)
    U->>GE: Iniciar Sesión
    GE->>KC: Redirección OIDC
    U->>KC: Usuario + contraseña (+ código 2FA)
    KC-->>GE: Token con roles del realm
    GE->>GE: Mapea roles → grupos (admin / operator / cajero / user)
    GE-->>U: Portal con menú según rol
```

### 2.2 Perfil y segundo factor (2FA)

- Acceda a **👤 Perfil** (menú lateral o el botón con su nombre arriba a la derecha).
- Desde allí puede abrir la gestión de seguridad de Keycloak para **activar o desactivar 2FA**.

### 2.3 Cerrar sesión

Presione **Cerrar Sesión** en la barra superior. Se cierra la sesión del portal y la sesión SSO.

---

## 3. Roles y matriz de permisos (RBAC)

### 3.1 Roles

Los roles se asignan en Keycloak y se sincronizan en cada inicio de sesión. Son **jerárquicos**: cada rol hereda los permisos de los inferiores.

```mermaid
flowchart LR
    A["👑 admin<br/>Administrador"] --> O["🧑‍💼 operator<br/>Operador / Supervisor"]
    O --> C["💵 cajero<br/>Cajero"]
    C --> U["👤 user<br/>Cliente"]
```

| Rol | Nombre en pantalla | Perfil |
|---|---|---|
| `admin` | Administrador | Parametriza el sistema (divisas, tasas, comisiones, límites), bóveda y panel de administración. |
| `operator` | Operador | Supervisa caja (arqueo en vivo), gestiona clientes, concilia pagos SIPAP y consulta reportes. |
| `cajero` | Cajero | Abre y cierra **su propio** turno, registra movimientos de efectivo y gestiona contingencias de facturación. |
| `user` | Usuario / Cliente | Opera en nombre de su(s) cliente(s): cotiza, registra transacciones, paga y descarga facturas. |

> Un usuario autenticado sin rol explícito recibe el rol `user`. El rol Keycloak `cashier` equivale a `cajero`.

### 3.2 Matriz de permisos por módulo

Leyenda: ✅ acceso completo · 👁️ solo consulta · 🔒 solo sus propios registros · ❌ sin acceso.

| Módulo / funcionalidad | Ruta | admin | operator | cajero | user |
|---|---|:-:|:-:|:-:|:-:|
| **Autenticación y perfil (2FA)** | `/auth/profile/` | ✅ | ✅ | ✅ | ✅ |
| **Cotizador** | `/rates/calculator/` | ✅ | ✅ | ✅ | ✅ |
| **Tablero de cotizaciones** | `/rates/dashboard/` | ✅ | ✅ | ✅ | ✅ |
| **Alertas de cotización** | `/rates/alerts/` | ✅ | ✅ | ✅ | ✅ |
| Divisas: listado | `/rates/currencies/` | ✅ | 👁️ | ❌ | ❌ |
| Divisas: alta / edición / activación | `/rates/currencies/create/` | ✅ | ❌ | ❌ | ❌ |
| Tasas de cambio: listado | `/rates/exchange-rates/` | ✅ | 👁️ | ❌ | ❌ |
| Tasas de cambio: alta / edición | `/rates/exchange-rates/create/` | ✅ | ❌ | ❌ | ❌ |
| Comisiones por segmento: listado / detalle | `/rates/commissions/` | ✅ | 👁️ | ❌ | ❌ |
| Comisiones: alta / edición / baja | `/rates/commissions/add/` | ✅ | ❌ | ❌ | ❌ |
| Límites operativos: listado / detalle | `/rates/limits/` | ✅ | 👁️ | ❌ | ❌ |
| Límites: alta / edición / baja | `/rates/limits/add/` | ✅ | ❌ | ❌ | ❌ |
| **Transacciones web** (crear, pagar, cancelar) | `/transactions/` | ✅ | ✅ | 🔒 | 🔒 |
| Medios de pago y de acreditación | `/payments/` | ✅ | ✅ | 🔒 | 🔒 |
| Conciliación SIPAP (back-office) | `/payments/sipap/…` | ✅ | ✅ | ❌ | ❌ |
| **Clientes** (alta, edición, baja lógica) | `/customers/` | ✅ | ✅ | ❌ | ❌ |
| **Caja**: tablero, abrir/cerrar turno, movimientos | `/cash/` | ✅ | ✅ | 🔒 | ❌ |
| Caja: detalle y acta de cierre de turno | `/cash/shifts/<id>/receipt/` | ✅ | ✅ | 🔒 | ❌ |
| Caja: **arqueo en vivo** (saldo teórico) | `/cash/shifts/<id>/status/` | ✅ | ✅ | ❌ | ❌ |
| Caja: bóveda y conciliación de inventario | `/cash/vault/` | ✅ | ❌ | ❌ | ❌ |
| **Kiosko** (terminal de autoservicio) | `/kiosk/` | ✅ | ✅ | ✅ | ✅ |
| **Facturas electrónicas** (ver, PDF, XML) | `/invoicing/facturas/<id>/` | ✅ | ✅ | ✅ | 🔒 |
| KuDE de una transacción | `/transactions/<id>/kude/` | ✅ | ✅ | 🔒 | 🔒 |
| Consulta pública de KuDE por CDC | `/kude/<cdc>/` | ✅ | ✅ | ✅ | ✅ |
| **Contingencia fiscal SIFEN** | `/invoicing/contingencia/` | ✅ | ✅ | ✅ | ❌ |
| **Reportes analíticos** (rentabilidad, CSV, PDF) | `/transactions/reports/` | ✅ | ✅ | ❌ | ❌ |
| **Panel de administración Django** | `/admin/` | ✅ | ❌ | ❌ | ❌ |
| Documentación técnica (Sphinx) | `/docs/` | ✅ | ✅ | ✅ | ✅ |

**Reglas de aislamiento (🔒):**

- **Cajero:** solo ve, cierra e imprime el acta de **los turnos que él abrió**. No ve el saldo teórico mientras el turno está abierto (arqueo ciego).
- **Cliente:** solo ve transacciones, medios de pago y facturas del **cliente activo** seleccionado en la barra superior (o de los clientes que tiene asignados).
- Intentar acceder a un recurso ajeno muestra un error de **acceso denegado (403)**.

---

## 4. Navegación general

El menú lateral (colapsable con el botón ☰) agrupa los módulos en secciones. Cada usuario ve solo las opciones habilitadas para su rol:

| Sección | Opciones | Visible para |
|---|---|---|
| **Operaciones** | 💱 Transacciones, 💳 Medios de Pago, 🏦 Medios de Acreditación | Usuarios con cliente activo, operador, admin |
| **Caja** | 💵 Cajas, 🧾 Contingencia SIFEN | Cajero, operador, admin |
| **Kiosko** | 🏧 Kiosko | Todos los usuarios autenticados |
| **Cotizaciones** | 🧮 Cotizador, 📈 Cotizaciones, 🔔 Alertas, 💱 Comisiones, 🛡️ Límites | Comisiones y Límites: operador y admin |
| **Clientes** | 👥 Clientes | Operador, admin |
| **Reportes y soporte** | 📊 Reportes Analíticos, 📚 Documentación, ⚙️ Panel Admin | Reportes: operador y admin · Panel Admin: admin |

**Selector de cliente activo.** Si su usuario representa a más de un cliente (por ejemplo, una persona y su empresa), elija con cuál operar desde el selector de la barra superior. Cotizaciones, límites y comisiones se calculan según el **segmento** de ese cliente (Minorista, Mayorista, Corporativo, VIP).

**Notificaciones (🔔).** La campana de la barra superior muestra las alertas de cotización cumplidas. Use **⚙️ Configurar alertas** para administrarlas.

---

## 5. Módulo Caja: turnos, movimientos y arqueo ciego

**Rol:** cajero (sus turnos), operador y admin (supervisión). **Menú:** Caja → 💵 Cajas.

### 5.1 Ciclo de vida de un turno

```mermaid
stateDiagram-v2
    [*] --> ABIERTO: Abrir turno<br/>(fondo inicial)
    ABIERTO --> ABIERTO: Movimientos de efectivo<br/>(transacciones, aportes, retiros)
    ABIERTO --> CUADRADO: Arqueo ciego<br/>sin diferencias
    ABIERTO --> CON_DIFERENCIAS: Arqueo ciego<br/>con sobrante/faltante
    CUADRADO --> [*]: Acta de cierre
    CON_DIFERENCIAS --> [*]: Acta de cierre<br/>(firma tesorería)
```

Reglas del turno:

- Una caja solo puede tener **un turno abierto** a la vez.
- Un cajero solo puede tener **un turno abierto** a la vez, en una sola caja.
- Un turno cerrado **no puede reabrirse** ni recibir movimientos.

### 5.2 Apertura de turno con fondo inicial

1. Ingrese a **💵 Cajas** y presione **Abrir Turno**.
2. Seleccione la **caja** (puesto físico). Si la caja tuvo un turno anterior, el sistema muestra los **saldos finales del turno previo** por divisa como referencia.
3. Declare el **fondo inicial** por divisa (o el desglose de billetes por denominación).
4. Si el fondo declarado **difiere** del saldo final del turno previo, el formulario exige una **justificación del descuadre**.
5. Confirme. El sistema:
   - Genera el número de turno `SHIFT-AAAAMMDD-CAJA-NNNN`.
   - Registra un movimiento de **Fondo Inicial** por cada divisa con monto mayor a cero.
   - Si hubo descuadre, crea un **ajuste de apertura** por divisa (*Sobrante* o *Faltante del turno previo*) y muestra un aviso: *"Turno … abierto … con N ajuste(s) de descuadre"*.

```mermaid
flowchart TD
    A[Seleccionar caja] --> B{¿Turno previo cerrado?}
    B -- No --> D[Declarar fondo inicial]
    B -- Sí --> C[Mostrar saldos finales del turno previo] --> D
    D --> E{¿Fondo = saldo previo?}
    E -- Sí --> F[Abrir turno]
    E -- No --> G[Exigir justificación] --> H[Abrir turno + Ajuste de apertura<br/>SOBRANTE / FALTANTE] --> F
    F --> I[Caja en estado ABIERTA]
```

### 5.3 Movimientos manuales de efectivo

Con un turno abierto, use **Registrar Movimiento** para:

| Tipo | Sentido | Uso típico |
|---|---|---|
| Aporte Manual / Dotación de Tesorería | Ingreso (+) | Tesorería refuerza el efectivo de la caja. |
| Retiro Manual / Remesa a Tesorería | Egreso (−) | Se retira excedente de la gaveta. |
| Ajuste por Sobrante / Faltante de Arqueo | +/− | Regularización autorizada. |

- El importe debe ser **mayor a cero**.
- Un egreso **no puede superar el saldo disponible** de la divisa: el sistema muestra *"Saldo insuficiente en caja…"*.
- Las transacciones en efectivo (caja o kiosko) generan sus movimientos **automáticamente**; no deben cargarse a mano.

### 5.4 Cierre de turno con arqueo ciego

El arqueo es **ciego**: durante el conteo el cajero **no ve el saldo teórico**, para que declare lo que realmente hay en la gaveta.

1. Desde **💵 Cajas**, presione **🔒 Cerrar y Arquear Turno** (o **🔒 Cerrar con arqueo ciego** desde el detalle del turno).
2. Cuente el efectivo e ingrese, **por divisa**, la cantidad de billetes y monedas de cada denominación (el sistema totaliza) o el total declarado.
3. Agregue observaciones si corresponde y confirme.
4. El sistema compara lo contado contra el saldo teórico (*fondo inicial + ingresos − egresos*) y revela el resultado:
   - **Cuadrado** (`RECONCILED`): *"¡Turno … cuadrado y cerrado con éxito! Sin diferencias de arqueo."*
   - **Con diferencias** (`DISCREPANCY`): *"El turno … fue cerrado con diferencias…"*, con el sobrante (+) o faltante (−) por divisa.
5. La caja queda **CERRADA** y liberada; el saldo contado será la referencia de apertura del próximo turno.

```mermaid
sequenceDiagram
    actor C as Cajero
    participant S as Sistema
    C->>S: Cerrar y Arquear Turno
    S-->>C: Formulario de conteo (sin saldo teórico)
    C->>S: Billetes contados por divisa y denominación
    S->>S: Diferencia = contado − (inicial + ingresos − egresos)
    alt Diferencia = 0 en todas las divisas
        S-->>C: Turno CUADRADO
    else Alguna diferencia
        S-->>C: Turno CON DIFERENCIAS (sobrante / faltante)
    end
    S-->>C: Detalle del turno + Acta imprimible
```

### 5.5 Acta de cierre de caja

En el detalle de un turno cerrado presione **🧾 Acta de cierre**; desde el acta, **🖨️ Imprimir Acta Oficial**. El acta incluye: datos de caja, cajero y horarios; saldo inicial, ingresos, egresos, saldo teórico, saldo declarado y diferencia por divisa; ajustes de apertura y cierre; desglose de billetes del arqueo; y espacio de **firmas de cajero y tesorería**. Puede imprimirse o guardarse como PDF desde el navegador.

### 5.6 Arqueo en vivo (supervisión)

**Rol:** operador / admin. Desde el tablero de cajas, abra **📊 Arqueo en vivo** de un turno abierto para ver, por divisa, el saldo teórico actualizado automáticamente y los últimos movimientos. Esta pantalla **no está disponible para el cajero** (preserva el arqueo ciego).

### 5.7 Bóveda e inventario de billetes (admin)

- **Bóveda** (`/cash/vault/`): stock de billetes por denominación y registro de depósitos.
- **Conciliación** (`/cash/admin/reconciliation/`): revisión del conteo de denominaciones declarado por el cajero frente al inventario esperado.

---

## 6. Módulo Kiosko: compra/venta multidivisa presencial

**Menú:** Kiosko → 🏧 Kiosko (`/kiosk/`). Pantalla táctil en modo oscuro pensada para el tótem de sucursal.

> **Requisito operativo:** las operaciones en efectivo del kiosko se asientan en un **turno de caja abierto** (preferentemente la caja del tótem). Si no hay ninguno abierto, el kiosko rechaza la operación (ver §13).

### 6.1 Paso a paso

1. **Selector multidivisa** — En *📤 Entrego (Origen)* elija la moneda que entrega el cliente y en *📥 Recibo (Destino)* la que recibirá. Con **⇄** se invierte el par. Si no existe cotización directa (ej. USD → BRL), el sistema aplica una **cotización cruzada** vía divisa pivote y lo indica con *⚡ Cotización Cruzada Activa*.
2. **Monto** — Elija si ingresa el importe que **ENTREGA** o el que **QUIERE RECIBIR** y cárguelo con el teclado numérico (⌫ borra el último dígito, **C** limpia).
3. **Identificación express** — Ingrese la **Cédula o RUC** y presione **Verificar**. Si el cliente no existe, complete el **registro rápido** y presione **Registrar y Continuar**. Es obligatorio para emitir la factura electrónica.
4. **Resumen de liquidación** — Revise tasa base, comisión del segmento, tasa neta aplicada, monto a entregar y **monto neto a recibir**.
5. Presione **⚡ CONFIRMAR OPERACION**. El sistema valida saldo y billetes del turno, registra la operación, asienta ingreso y egreso en caja y **emite la factura electrónica**.
6. Se muestra **¡Operación Liquidada con Éxito!** con acceso al **KuDE** (ver, PDF, XML) y al comprobante de caja con código QR.

```mermaid
flowchart LR
    A[1. Elegir par<br/>origen ⇄ destino] --> B[2. Ingresar monto]
    B --> C[3. Cédula / RUC<br/>Verificar o Registrar]
    C --> D[4. Revisar resumen]
    D --> E[⚡ Confirmar]
    E --> F{Validaciones}
    F -- Turno abierto + saldo + billetes OK --> G[Movimientos de caja IN/OUT]
    G --> H[Factura electrónica + KuDE]
    H --> I[¡Operación Liquidada!]
    F -- Falla --> X[Mensaje de error<br/>sin registrar nada]
```

### 6.2 Seguridad de la terminal

- Tras un período de inactividad aparece **⚠️ ¿Sigues Operando?** con cuenta regresiva; si no se presiona **CONTINUAR OPERANDO**, la terminal se reinicia y borra los datos cargados.
- **🔄 Reiniciar** cancela la operación en curso; **✕ Salir** abandona el kiosko.

### 6.3 Validaciones del kiosko

| Validación | Mensaje típico |
|---|---|
| Monto mayor a cero | *"El monto debe ser estrictamente positivo."* |
| Cliente identificado | *"Debe validar o registrar un cliente antes de operar."* |
| Cotización disponible para el par | *"No existe cotización disponible."* |
| Límite operativo del segmento | Mensaje del límite excedido |
| Turno de caja abierto | *"No hay ningún turno de caja abierto para procesar operaciones en efectivo…"* |
| Saldo suficiente en la divisa a entregar | *"Saldo insuficiente en turno …"* |
| Billetes que permitan armar el importe exacto | *"Denominaciones físicas insuficientes en caja …"* |
| Billetes de curso legal aceptados por el tótem | *"Denominación de billete … no permitida…"* |

Si una validación falla, **no se registra ninguna operación ni movimiento de caja**.

---

## 7. Operaciones web y pagos digitales (Stripe / SIPAP)

**Rol:** cliente (con cliente activo), operador, admin. **Menú:** Operaciones → 💱 Transacciones.

> Las operaciones web **no admiten pago en efectivo**: el efectivo se opera solo en caja o kiosko.

### 7.1 Registrar una operación

1. Consulte el **🧮 Cotizador** para conocer la tasa neta de su segmento (opcional).
2. En **💱 Transacciones** presione **📋 Registrar Orden de Cambio**.
3. Elija **tipo** (*Compra* o *Venta de Divisas*), divisas, monto, **medio de pago** y **medio de acreditación** (cuenta o billetera donde recibirá los fondos).
4. Revise el resumen y **confirme**. La transacción queda **PENDIENTE DE PAGO** con la cotización **congelada durante 5 minutos**.

### 7.2 Checkout de pago

En el **💳 Checkout de Pago** se muestra el resumen de liquidación, el cliente titular y el **temporizador** de cotización congelada. Elija un método:

#### a) Tarjeta internacional — Stripe

1. Presione **Pagar … con Stripe**.
2. Complete los datos de la tarjeta en la página segura de Stripe (admite 3-D Secure).
3. Al aprobarse el pago, Stripe notifica al sistema y la transacción pasa a **COMPLETADA**; se emite la factura electrónica.

#### b) Transferencia bancaria local — SIPAP

1. Transfiera el importe desde su banca digital a la **cuenta recaudadora** que muestra la pantalla (banco, titular, RUC, número de cuenta). Use **📋 Copiar Referencia** e incluya el **concepto/referencia** indicado.
2. Presione **📝 Cargar Comprobante SIPAP**, ingrese el **código de transferencia** de su banco (y opcionalmente banco, cuenta y titular remitente) y presione **Confirmar y Conciliar Pago**.
3. El sistema concilia el pago y completa la transacción.

> En entornos de prueba está disponible **⚡ Simular Transferencia**, que genera una transferencia SIPAP simulada sin mover fondos reales.

```mermaid
flowchart TD
    A[Transacción PENDIENTE<br/>cotización congelada 5 min] --> B{Método de pago}
    B -- Stripe --> C[Checkout seguro Stripe] --> D[Webhook de confirmación]
    B -- SIPAP --> E[Transferencia bancaria] --> F[Cargar comprobante] --> G[Conciliación]
    D --> H[COMPLETADA]
    G --> H
    H --> I[Factura electrónica + KuDE]
    A -- Expira el temporizador o el cliente cancela --> J[CANCELADA]
```

### 7.3 Seguimiento y cancelación

- En **💱 Transacciones** verá el estado de cada orden: *Pendiente de Pago*, *Completada / Liquidada* o *Cancelada / Expirada*.
- Mientras está pendiente, una transacción puede anularse desde su detalle con **❌ Anular Orden**.
- Desde el detalle de una transacción completada se accede al **comprobante** y al **KuDE**.

### 7.4 Conciliación SIPAP en back-office (operador / admin)

Operador y administrador disponen de los servicios de conciliación SIPAP para **confirmar**, **consultar el estado** o **rechazar** depósitos por código de transferencia cuando la conciliación automática no fue posible.

---

## 8. Facturación electrónica y KuDE

Cada operación completada emite una **factura electrónica** (SIFEN, vía el proveedor Factura Segura). El **KuDE** es su representación imprimible.

### 8.1 Consultar el KuDE de una operación

1. Abra la transacción (portal web) o use el enlace de la pantalla de éxito del kiosko.
2. Presione **📄 Ver KuDE**. Verá la factura con datos del emisor y receptor, detalle e importes, impuestos y código de verificación.
3. Descargue el **PDF** para imprimir o el **XML** firmado.
4. Si la factura aún no figura como aprobada, use **🔄 Actualizar SIFEN** para consultar su estado.

**Quién puede verlo:** el cliente titular de la operación (o usuario asignado a ese cliente), el usuario que registró la transacción, y operador/admin.

### 8.2 Consulta por CDC

Toda factura posee un **CDC** (Código de Control de 44 dígitos). Con él puede consultarse el comprobante en `/kude/<CDC>/` sin necesidad de navegar por el portal.

### 8.3 Estados SIFEN

| Estado | Significado |
|---|---|
| Emitido | Factura generada y enviada. |
| Aprobado / Autorizado | Aceptada por SIFEN. |
| Rechazado | SIFEN la rechazó; requiere revisión de datos. |
| Contingencia | No se pudo contactar al proveedor; queda en cola de reintento (ver §13.3). |

---

## 9. Cotizaciones, comisiones, límites y alertas

| Pantalla | Qué permite | Rol |
|---|---|---|
| **🧮 Cotizador** | Calcular la tasa neta y el monto a recibir según el segmento del cliente activo. | Todos |
| **📈 Cotizaciones** | Tablero de tasas vigentes y su evolución histórica. | Todos |
| **🔔 Alertas** | Crear, editar y activar/desactivar alertas: el sistema notifica cuando una tasa alcanza el valor objetivo. | Todos |
| **💱 Comisiones** | Bonificación de spread por segmento (Minorista, Mayorista, Corporativo, VIP). | Consulta: operador · Gestión: admin |
| **🛡️ Límites** | Montos máximos por segmento y divisa; las operaciones que los superan se rechazan. | Consulta: operador · Gestión: admin |
| **Divisas y tasas** | Alta, edición y activación de divisas y tasas de compra/venta (`/rates/currencies/`, `/rates/exchange-rates/`). | Admin (operador: consulta) |

---

## 10. Clientes y medios de pago

### 10.1 Gestión de clientes (operador / admin)

En **👥 Clientes** puede listar, crear (**Nuevo Cliente**), ver, editar y eliminar clientes (nombre, documento/RUC, segmento, contacto).

**Eliminación segura:** al presionar **Eliminar** se solicita confirmación. Si el cliente tiene transacciones o cuentas vinculadas, **no se borra**: se realiza una **baja lógica** (queda inactivo) para preservar la trazabilidad.

### 10.2 Medios de pago y de acreditación (cliente)

- **💳 Medios de Pago:** tarjetas, cuentas o billeteras desde las que paga. Puede crear, editar, activar/desactivar, eliminar y marcar uno como **predeterminado**.
- **🏦 Medios de Acreditación:** cuentas donde recibe el dinero de sus operaciones, con las mismas acciones.

Los medios pertenecen al **cliente activo**; cambie de cliente en la barra superior para gestionar los de otro.

---

## 11. Reportes analíticos

**Rol:** operador / admin. **Menú:** Reportes y soporte → 📊 Reportes Analíticos.

El reporte de rentabilidad cambiaria muestra **volumen operado**, **ganancia por spread**, **comisiones**, **margen** y desgloses por segmento, par de divisas, sucursal/caja (o canal online) y evolución diaria. Todos los montos se normalizan a **PYG**.

**Filtros:** período (*7, 30, 90 días, último año, todo* o rango de fechas), divisa, segmento, tipo de operación, estado (por defecto solo *Completadas*), sucursal y caja.

**Exportación:** **CSV** (planilla) o **PDF** con los filtros aplicados.

---

## 12. Administración

**Rol:** admin. **Menú:** ⚙️ Panel Admin (`/admin/`).

Desde el panel de administración se gestionan los datos maestros: divisas, tasas, comisiones y límites, entidades financieras, cajas registradoras, configuración del proveedor de facturación y la cuota de emisión.

**Altas de usuarios y roles:** se realizan en **Keycloak** (realm de Global Exchange). Asigne al usuario uno de los roles `admin`, `operator`, `cajero` (o `cashier`) o `user`; el cambio se aplica en su próximo inicio de sesión.

---

## 13. Solución de contingencias frecuentes

### 13.1 Acceso

| Síntoma | Causa probable | Solución |
|---|---|---|
| No veo un módulo en el menú | Su rol no lo habilita (ver §3.2). | Solicite al administrador el rol correspondiente en Keycloak y vuelva a iniciar sesión. |
| "Acceso denegado" (403) al abrir un turno o factura | El recurso pertenece a otro cajero o cliente. | Verifique el cliente activo o pida a un operador que lo consulte. |
| El menú *Operaciones* no aparece | No tiene cliente activo asociado. | Pida a un operador que le asigne el cliente o selecciónelo en la barra superior. |
| Perdí el dispositivo de 2FA | — | El administrador debe restablecer el segundo factor en Keycloak. |

### 13.2 Caja

| Síntoma | Causa | Solución |
|---|---|---|
| *"Ya cuenta con el turno … abierto"* | El cajero ya tiene otro turno abierto. | Cierre primero ese turno (puede estar en otra caja). |
| *"La caja … ya se encuentra abierta"* | Otro cajero tiene un turno abierto en esa caja. | Elija otra caja o pida al titular que cierre su turno. |
| *"La caja … está deshabilitada"* | Caja inactiva. | El administrador debe habilitarla. |
| Se exige justificación al abrir | El fondo declarado no coincide con el cierre anterior. | Recuente; si la diferencia es real, justifíquela: quedará como ajuste de apertura. |
| *"Saldo insuficiente en caja…"* al registrar un retiro | El egreso supera el saldo de la divisa. | Verifique el monto o solicite una dotación de tesorería. |
| Turno cerrado con diferencias | El conteo no coincide con el saldo teórico. | Imprima el acta, recuente y obtenga la firma de tesorería. El turno **no puede reabrirse**; la diferencia queda registrada. |
| No puedo ver el arqueo en vivo | Reservado a supervisión (arqueo ciego). | Comportamiento esperado para el rol cajero. |

### 13.3 Kiosko y facturación

| Síntoma | Causa | Solución |
|---|---|---|
| *"No hay ningún turno de caja abierto…"* | No existe turno abierto para respaldar el efectivo. | Un cajero debe abrir turno en la caja del tótem (§5.2). |
| *"Saldo insuficiente en turno…"* o *"Denominaciones físicas insuficientes…"* | La caja no tiene efectivo o billetes para armar el importe. | Dotar la caja (Aporte Manual) o ajustar el monto. |
| *"No existe cotización disponible"* | No hay tasa vigente para el par ni ruta cruzada. | El administrador debe cargar o activar la tasa. |
| La pantalla del kiosko se reinició | Inactividad. | Inicie nuevamente la operación. |
| Factura en estado **Contingencia** | El proveedor (Factura Segura / SIFEN) no respondió. La operación **igual se liquidó** y el efectivo se asentó. | Ver procedimiento abajo. |

**Procedimiento de contingencia fiscal SIFEN** (cajero / operador / admin):

```mermaid
flowchart LR
    A[Proveedor SIFEN no responde] --> B[Operación liquidada<br/>+ asiento de caja]
    B --> C[Factura en CONTINGENCIA<br/>encolada para reintento]
    C --> D{Reintento}
    D -- Automático o<br/>🔄 Procesar Cola --> E{¿Responde?}
    E -- Sí --> F[Factura sincronizada]
    E -- No --> G[Nuevo intento programado]
    G --> D
    G -- Se agotan los intentos --> H[Reintentos Agotados<br/>revisión manual]
```

1. Ingrese a **Caja → 🧾 Contingencia SIFEN** (`/invoicing/contingencia/`).
2. Revise los indicadores: *En Contingencia*, *Cola Pendiente*, *Sincronizadas* y *Reintentos Agotados*, y la tabla con intentos, próximo reintento y último error de cada factura.
3. Restablecido el servicio, presione **🔄 Procesar Cola de Reintentos Ahora**.
4. Las facturas con **reintentos agotados** deben revisarse según el último error; corregido el problema, vuelva a procesar la cola.

> Soporte técnico: la cola también puede procesarse por consola con `python manage.py sync_sifen_contingencies`.

### 13.4 Pagos digitales

| Síntoma | Causa | Solución |
|---|---|---|
| Expiró el temporizador del checkout | Pasaron los 5 minutos de cotización congelada. | Registre una nueva transacción con la tasa vigente. |
| Pagué con Stripe y la orden sigue pendiente | La confirmación de Stripe aún no llegó. | Espere unos minutos y actualice; si persiste, contacte a un operador con la referencia de la orden. |
| El comprobante SIPAP no concilia | Código, monto o referencia incorrectos. | Verifique el código del ticket bancario y que el concepto incluya la referencia; un operador puede conciliarlo manualmente. |
| No aparece el pago en efectivo en la web | Restricción del canal online. | El efectivo se opera solo en caja o kiosko. |

---

## 14. Glosario

| Término | Definición |
|---|---|
| **Arqueo ciego** | Conteo de cierre en el que el cajero no ve el saldo esperado. |
| **Ajuste de apertura** | Registro automático de la diferencia entre el fondo inicial declarado y el cierre del turno previo. |
| **CDC** | Código de Control de 44 dígitos que identifica una factura electrónica. |
| **Cliente activo** | Cliente en cuyo nombre opera el usuario en la sesión actual. |
| **Cotización cruzada** | Tasa calculada entre dos divisas sin par directo, usando una divisa pivote. |
| **KuDE** | Representación gráfica (imprimible) de la factura electrónica. |
| **Segmento** | Clasificación del cliente (Minorista, Mayorista, Corporativo, VIP) que define comisiones y límites. |
| **SIFEN** | Sistema Integrado de Facturación Electrónica Nacional (Paraguay). |
| **SIPAP** | Sistema de Pagos del Paraguay (transferencias interbancarias del BCP). |
| **Spread** | Diferencia entre tasa de venta y de compra; fuente de ganancia de la casa de cambios. |
| **Turno de caja** | Período de operación de un cajero en una caja, desde la apertura hasta el arqueo de cierre. |
