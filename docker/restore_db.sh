#!/usr/bin/env bash
# Restaura una copia generada por backup_db.sh y reinicia los servicios dependientes.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

BACKUP_DIRECTORY="${1:-}"
FORCE="${2:-}"
[ -n "$BACKUP_DIRECTORY" ] && [ "$#" -le 2 ] || { echo "Uso: $0 <directorio-del-respaldo> [--force]" >&2; exit 1; }
[ "$FORCE" = "" ] || [ "$FORCE" = "--force" ] || { echo "Uso: $0 <directorio-del-respaldo> [--force]" >&2; exit 1; }
BACKUP_DIRECTORY="$(cd "$BACKUP_DIRECTORY" && pwd)"

DB_USER="${DB_USER:-postgres}"
APP_DB_NAME="${DB_NAME:-global_exchange_db}"
KEYCLOAK_DB_NAME="${KEYCLOAK_DB_NAME:-keycloak_db}"
COMPOSE=(docker compose)

for database in "$APP_DB_NAME" "$KEYCLOAK_DB_NAME"; do
  [ -f "$BACKUP_DIRECTORY/$database.sql" ] || { echo "No se encontró $database.sql en $BACKUP_DIRECTORY." >&2; exit 1; }
done

if [ "$FORCE" != "--force" ]; then
  read -r -p "Esto reemplazará los datos actuales de $APP_DB_NAME y $KEYCLOAK_DB_NAME. Escribe RESTORE para continuar: " confirmation
  [ "$confirmation" = "RESTORE" ] || { echo 'Restauración cancelada.'; exit 0; }
fi

command -v docker >/dev/null 2>&1 || { echo 'Docker no está instalado o no está disponible en PATH.' >&2; exit 1; }
docker info >/dev/null
[ -n "$("${COMPOSE[@]}" ps --status running -q db)" ] || { echo 'El contenedor de base de datos no está en ejecución. Ejecuta primero docker compose up -d.' >&2; exit 1; }

restart_services() {
  echo '==> Iniciando servicios restaurados'
  "${COMPOSE[@]}" start keycloak web
}
trap restart_services EXIT

echo '==> Deteniendo servicios que usan las bases de datos'
"${COMPOSE[@]}" stop web keycloak
for database in "$APP_DB_NAME" "$KEYCLOAK_DB_NAME"; do
  echo "==> Restaurando $database"
  "${COMPOSE[@]}" exec -T db psql --username="$DB_USER" --dbname="$database" --set ON_ERROR_STOP=1 < "$BACKUP_DIRECTORY/$database.sql"
done

echo 'Restauración completada. No ejecutes seed_data después de restaurar este respaldo.'
