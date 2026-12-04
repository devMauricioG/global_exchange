#!/usr/bin/env bash
# Crea una copia portable de las bases de Django y Keycloak.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

OUTPUT_DIRECTORY="${1:-$ROOT_DIR/docker/backups/$(date -u +%Y%m%d-%H%M%S)}"
[ "$#" -le 1 ] || { echo "Uso: $0 [directorio-de-salida]" >&2; exit 1; }

DB_USER="${DB_USER:-postgres}"
APP_DB_NAME="${DB_NAME:-global_exchange_db}"
KEYCLOAK_DB_NAME="${KEYCLOAK_DB_NAME:-keycloak_db}"
COMPOSE=(docker compose)

command -v docker >/dev/null 2>&1 || { echo 'Docker no está instalado o no está disponible en PATH.' >&2; exit 1; }
docker info >/dev/null
"${COMPOSE[@]}" version >/dev/null
[ -n "$("${COMPOSE[@]}" ps --status running -q db)" ] || { echo 'El contenedor de base de datos no está en ejecución. Ejecuta primero docker compose up -d.' >&2; exit 1; }

mkdir -p "$OUTPUT_DIRECTORY"
for database in "$APP_DB_NAME" "$KEYCLOAK_DB_NAME"; do
  echo "==> Generando respaldo de $database"
  "${COMPOSE[@]}" exec -T db pg_dump --username="$DB_USER" --dbname="$database" --clean --if-exists --no-owner --no-privileges > "$OUTPUT_DIRECTORY/$database.sql"
done

{
  echo "Fecha UTC: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "Base aplicación: $APP_DB_NAME.sql"
  echo "Base Keycloak: $KEYCLOAK_DB_NAME.sql"
} > "$OUTPUT_DIRECTORY/README.txt"

echo "Respaldo creado en: $OUTPUT_DIRECTORY"
