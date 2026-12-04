# Guía de Pruebas por Módulos y Roles — Global Exchange

Para consultar la guía actualizada con la preparación de Keycloak, los datos de
la seed, el flujo de cliente, cajero y kiosco, acceda al documento oficial:

👉 **[Manual de pruebas funcionales](documentacion/Proyecto/MANUAL_DE_USUARIO.md)**

---

### Resumen Rápido de Credenciales y Seeding

Ejecutar dentro del contenedor `web` (recomendado si levantaste el proyecto con Docker):

* **Desarrollo (`docker-compose.yml`):**
  ```bash
  docker compose exec web python manage.py seed_data
  ```
* **Producción (`deploy_prod.ps1` / `docker-compose.prod.yml`):**
  > **Nota:** `deploy_prod.ps1` / `deploy_prod.sh` solo ejecutan `seed_operational_data` (catálogos seguros) y **no** crean usuarios de prueba. Si deseas cargar los datos de prueba en ese entorno, ejecuta:
  ```bash
  docker compose --env-file .env.prod -f docker-compose.prod.yml exec web python manage.py seed_data
  ```
* **Sin Docker (entorno virtual local activado):**
  ```bash
  python manage.py seed_data
  ```

**Contraseña unificada:** `Password123!`

| Usuario | Rol | Segmento | Propósito |
|---|---|---|---|
| **`admin`** | Administrador | Staff | Parametrización de monedas, tasas, comisiones, límites y bancos. |
| **`operador`** | Operador de Caja | Staff | Consulta de transacciones y emisión de comprobantes. |
| **`cliente_minorista`** | Cliente | Minorista (MIN) | Operaciones cambiarias estándar y límites base. |
| **`cliente_vip`** | Cliente | VIP (VIP) | Cotizaciones con spread bonificado y límites extendidos. |
| **`cliente_corporativo`** | Cliente | Corporativo (COR) | Operaciones de alto volumen y multirrepresentación. |
| **`cliente_mayorista`** | Cliente | Mayorista (MAY) | Operaciones mayoristas comerciales. |

Consulte el documento completo para los flujos paso a paso de cada módulo.

### Pruebas Unitarias Automatizadas con Mocks (SCRUM-153)

Suites aisladas (`SimpleTestCase`, sin base de datos: cualquier consulta real al ORM hace fallar el test) para los flujos del Sprint 6:

| Archivo | Flujo cubierto |
|---|---|
| `apps/cash/tests/test_scrum_153_shift_opening_mocks.py` | Apertura de turnos y ajustes automáticos contra el turno previo (SCRUM-139). |
| `apps/cash/tests/test_scrum_153_blind_count_mocks.py` | Arqueo manual/ciego, cierre y conciliación de turno (SCRUM-140). |
| `transactions/tests/test_scrum_153_kiosk_cash_validation_mocks.py` | Validación de saldo, denominaciones y turno abierto en Kiosko (SCRUM-137). |
| `transactions/tests/test_scrum_153_profit_calculation_mocks.py` | Cálculo de ganancias por spread y comisión, normalización a PYG (SCRUM-151). |

Utilidades compartidas en `config/test_mocks.py` (`NoDbAtomicMixin`, `queryset_mock`, `fake_currency`).

```bash
python manage.py test apps.cash.tests.test_scrum_153_shift_opening_mocks apps.cash.tests.test_scrum_153_blind_count_mocks transactions.tests.test_scrum_153_kiosk_cash_validation_mocks transactions.tests.test_scrum_153_profit_calculation_mocks
```
