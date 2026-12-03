# Informe Final del Proyecto

> **Proyecto:** Global Exchange — Casa de Cambio Digital e Híbrida  
> **Equipo:** Mauricio González, Armando Machuca, Pablo Elizeche y Felipe Rivas  
> **Nota de maquetación:** este contenido corresponde al cuerpo del informe. La carátula se incorporará según el formato institucional antes de exportar el PDF.

## 1. Introducción

Global Exchange es una plataforma para la gestión de una casa de cambio que integra canales digitales y presenciales. Su propósito es permitir la consulta de cotizaciones, la administración de clientes y operaciones de compra y venta de divisas, la liquidación mediante diversos medios de pago y la emisión de documentos tributarios electrónicos. La solución también incorpora gestión de caja, turnos, arqueo, terminal de autoservicio y reportes analíticos, de modo que cubre tanto la atención en línea como la operación física de sucursal.

La implementación se construyó con Django y PostgreSQL, empleando Docker Compose para reproducir los entornos. La autenticación y autorización se centralizan en Keycloak mediante OpenID Connect, mientras que los controles por rol protegen las funciones de administración, operación, caja y consulta. El producto se complementa con pruebas automatizadas, documentación generada con Sphinx y scripts de despliegue, respaldo y restauración para facilitar su evaluación y continuidad técnica.

## 2. Equipo de trabajo y perfiles

El equipo estuvo integrado por Mauricio González, Armando Machuca, Pablo Elizeche y Felipe Rivas. Se adoptó una organización colaborativa: todos los integrantes participaron de manera flexible en análisis, desarrollo, pruebas, documentación e integración, según las necesidades de cada sprint.

Mauricio González ejerció además la función de Scrum Master, administrando el tablero de Jira, facilitando la planificación, el seguimiento de tareas y la revisión de los avances. Los demás integrantes actuaron como desarrolladores y responsables de aseguramiento de calidad, contribuyendo con la implementación de módulos, pruebas unitarias e integración de componentes. Esta distribución permitió compartir conocimiento técnico y mantener una visión común del producto, evitando dependencias excesivas de una única persona.

## 3. Proceso utilizado en el proyecto

El trabajo se organizó con un enfoque ágil basado en Scrum. Los requerimientos fueron descompuestos en épicas, historias de usuario y tareas identificadas mediante tickets SCRUM; estas se planificaron en iteraciones, se asignaron en Jira y se revisaron al cierre de cada sprint. La priorización se orientó a entregar incrementos funcionales: primero se establecieron la base del proyecto, la gestión de identidad y clientes; posteriormente se incorporaron operaciones cambiarias, pagos, facturación, caja, kiosco, reportes y automatización operativa.

Para el control de versiones se aplicó Git Flow. Cada funcionalidad se desarrolló en una rama `feature/SCRUM-<id>` a partir de `develop`; los ajustes urgentes se trataron en ramas `hotfix`; y las entregas se registraron mediante ramas principales y etiquetas de versión. Este esquema permitió aislar cambios, conservar trazabilidad entre el código y las tareas de Jira, y reducir riesgos de integración.

La calidad se incorporó mediante pruebas unitarias e integración con Django/PyUnit, controles de roles, transacciones atómicas y proveedores simulados para servicios externos. La documentación técnica se mantuvo con docstrings y Sphinx, mientras que Docker Compose normalizó los servicios Django, PostgreSQL, Keycloak y Mailpit. Finalmente, los scripts de despliegue, seeding, backup y restore facilitaron la reproducibilidad del entorno entre integrantes y para la entrega académica.

## 4. Oportunidades de mejora

El proceso puede fortalecerse mediante una estimación y distribución de tareas más tempranas, especialmente para evitar la concentración de actividades de integración, documentación y validación cerca del cierre de una iteración. También conviene formalizar revisiones cruzadas de código con mayor frecuencia, para detectar decisiones técnicas inconsistentes antes de integrar funcionalidades complejas.

Asimismo, las pruebas automatizadas y la actualización de documentación deben acompañar cada historia desde su desarrollo inicial, en lugar de consolidarse al final. Para integraciones externas, como facturación y pasarelas de pago, resulta conveniente definir desde el refinamiento los contratos, modos de prueba, credenciales y escenarios de contingencia. Estas mejoras reducirán retrabajo y facilitarán una entrega más predecible.

## 5. Lecciones aprendidas

El proyecto evidenció que la trazabilidad entre requerimientos, tareas, ramas, pruebas y documentación es esencial para gestionar un sistema con varios módulos interdependientes. También confirmó el valor de los entornos reproducibles: Docker, datos semilla idempotentes y scripts de respaldo reducen diferencias entre equipos y aceleran la verificación.

En el plano técnico, se aprendió que la seguridad debe diseñarse de manera transversal. La centralización de identidad con Keycloak, la autorización RBAC y los controles de propiedad de recursos son más efectivos cuando se integran desde el modelo, los servicios y las vistas. Finalmente, los proveedores simulados y las pruebas sin consumo de servicios reales permitieron validar flujos críticos de forma segura y repetible.

## 6. Experiencias importantes

Entre las experiencias más relevantes se encuentran la integración de Keycloak con Django mediante OIDC, la gestión de roles y la separación de permisos entre administradores, operadores, cajeros y clientes. También fue significativo implementar operaciones cambiarias con reglas de límites, cotizaciones congeladas, confirmación de pagos y transacciones atómicas.

La evolución hacia un modelo híbrido incorporó cajas, turnos, arqueo e inventario de efectivo, junto con un tótem de autoservicio vinculado a la disponibilidad real de caja. En facturación electrónica se aplicaron proveedores intercambiables, generación de KuDE/XML y mecanismos de contingencia. Por último, la incorporación de reportes de rentabilidad, exportaciones y herramientas de operación técnica permitió consolidar el producto como una solución demostrable de extremo a extremo.

## 7. Contraste de requerimientos de IS1 con el proyecto implementado

| Requerimiento de IS1 | Implementación en Global Exchange |
| --- | --- |
| Usuarios, autenticación y roles | Keycloak/OIDC, JWT, roles RBAC y restricciones por función. |
| Clientes y segmentación | CRUD de clientes, segmentos, representantes y selector de cliente activo. |
| Compra, venta y cotizaciones | Catálogo multidivisa, tasas, simulación, límites, comisiones, historial y transacciones con estados. |
| Pagos e historial | Medios de pago y acreditación, integración simulada de Stripe/SIPAP e historial transaccional. |
| Facturación electrónica | Facturas electrónicas, KuDE/XML, proveedores mock/live y contingencia SIFEN. |
| Reportes y ganancias | Tablero analítico, filtros, evolución de tasas y exportación CSV/PDF. |
| Notificaciones y configuración | Alertas de tasas, administración de monedas, tasas, comisiones y métodos de pago. |

Además de los requerimientos base, el proyecto amplió el alcance con operación presencial: cajas de sucursal, turnos, arqueo ciego, inventario por denominación, tótem de autoservicio, automatización de despliegue y mecanismos de backup/restore. Estas extensiones responden a la necesidad de una casa de cambio híbrida y fortalecen la demostración de procesos operativos, seguridad y calidad de software.

## 8. Conclusiones

Global Exchange alcanza el objetivo de transformar el escenario de una casa de cambio tradicional en una plataforma digital e híbrida, con controles de seguridad, trazabilidad operativa y mecanismos de calidad. El producto implementa los módulos funcionales centrales definidos en IS1 y los extiende para atender operaciones presenciales y de autoservicio.

El proceso aplicado permitió organizar el trabajo incrementalmente, mantener trazabilidad mediante Jira y Git Flow, y respaldar el funcionamiento mediante pruebas y documentación. Las oportunidades de mejora identificadas constituyen una base concreta para continuar madurando el proceso del equipo. En conjunto, el proyecto demuestra la aplicación integrada de análisis, diseño, desarrollo, pruebas, despliegue y documentación dentro de un ciclo de ingeniería de software.
