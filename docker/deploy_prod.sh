#!/usr/bin/env bash
# Despliegue reproducible de producción (SCRUM-148).
set -euo pipefail

SKIP_SEED=false
if [ "${1:-}" = "--skip-seed" ]; then
  SKIP_SEED=true
  shift
fi
[ "$#" -eq 0 ] || { echo "Uso: $0 [--skip-seed]" >&2; exit 1; }

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

ENV_FILE="${ENV_FILE:-.env.prod}"
[ -f "$ENV_FILE" ] || { echo "No existe $ENV_FILE. Creelo a partir de .env.prod.example." >&2; exit 1; }

set -a
# shellcheck disable=SC1090
source "$ENV_FILE"
set +a

: "${DB_PASSWORD:?DB_PASSWORD es obligatorio}"
: "${SECRET_KEY:?SECRET_KEY es obligatorio}"

COMPOSE=(docker compose --env-file "$ENV_FILE" -f docker-compose.prod.yml)
MAX_ATTEMPTS="${HEALTHCHECK_ATTEMPTS:-30}"
WAIT_SECONDS="${HEALTHCHECK_INTERVAL:-2}"
KEYCLOAK_REALM="${KEYCLOAK_REALM:-GlobalExchangeRealm}"

require_command() { command -v "$1" >/dev/null 2>&1 || { echo "Falta el comando requerido: $1" >&2; exit 1; }; }
require_docker() { require_command docker; require_command curl; docker info >/dev/null; "${COMPOSE[@]}" version >/dev/null; }
show_logs_and_fail() { echo "$2" >&2; "${COMPOSE[@]}" logs --tail=100 "$1" >&2 || true; exit 1; }
wait_for_container() {
  local service="$1" attempt container status
  for ((attempt = 1; attempt <= MAX_ATTEMPTS; attempt++)); do
    container="$("${COMPOSE[@]}" ps -q "$service")"
    if [ -n "$container" ]; then
      status="$(docker inspect --format '{{.State.Status}}' "$container")"
      [ "$status" = "running" ] && return
    fi
    sleep "$WAIT_SECONDS"
  done
  show_logs_and_fail "$service" "El contenedor $service no quedó en ejecución."
}
wait_for_http() {
  local service="$1" url="$2" attempt
  for ((attempt = 1; attempt <= MAX_ATTEMPTS; attempt++)); do
    curl --fail --silent --show-error --max-time 5 "$url" >/dev/null && return
    sleep "$WAIT_SECONDS"
  done
  show_logs_and_fail "$service" "El servicio $service no respondió en $url."
}

require_docker
echo '==> Construyendo e iniciando servicios de producción'
"${COMPOSE[@]}" up -d --build
for service in db mailpit keycloak web; do wait_for_container "$service"; done

echo '==> Aplicando migraciones'
"${COMPOSE[@]}" exec -T web python manage.py migrate --noinput
if [ "$SKIP_SEED" = true ]; then
  echo '==> Se omitió la carga de catálogos operativos (--skip-seed)'
else
  echo '==> Cargando catálogos operativos seguros'
  "${COMPOSE[@]}" exec -T web python manage.py seed_operational_data
fi

echo '==> Verificando disponibilidad operativa'
"${COMPOSE[@]}" exec -T db pg_isready -U "${DB_USER:-postgres}" -d "${DB_NAME:-global_exchange_db}"
"${COMPOSE[@]}" exec -T web python manage.py check --deploy
wait_for_http mailpit 'http://localhost:8025/api/v1/info'
wait_for_http keycloak "http://localhost:8080/realms/${KEYCLOAK_REALM}/.well-known/openid-configuration"
wait_for_http web 'http://localhost:8000/'
"${COMPOSE[@]}" ps
echo 'Despliegue de producción completado.'
