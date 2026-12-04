[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$BackupDirectory,
    [switch]$Force
)

$ErrorActionPreference = 'Stop'
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $ProjectRoot
$BackupDirectory = (Resolve-Path -LiteralPath $BackupDirectory).Path

$DbUser = if ($env:DB_USER) { $env:DB_USER } else { 'postgres' }
$AppDbName = if ($env:DB_NAME) { $env:DB_NAME } else { 'global_exchange_db' }
$KeycloakDbName = if ($env:KEYCLOAK_DB_NAME) { $env:KEYCLOAK_DB_NAME } else { 'keycloak_db' }
foreach ($database in @($AppDbName, $KeycloakDbName)) {
    if (-not (Test-Path -LiteralPath (Join-Path $BackupDirectory "$database.sql") -PathType Leaf)) {
        throw "No se encontró $database.sql en $BackupDirectory."
    }
}

if (-not $Force) {
    $confirmation = Read-Host "Esto reemplazará los datos actuales de $AppDbName y $KeycloakDbName. Escribe RESTORE para continuar"
    if ($confirmation -cne 'RESTORE') { Write-Host 'Restauración cancelada.'; exit 0 }
}

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) { throw 'Docker no está instalado o no está disponible en PATH.' }
& docker info | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'Docker no está en ejecución.' }
$dbContainer = (& docker compose ps --status running -q db).Trim()
if (-not $dbContainer) { throw 'El contenedor de base de datos no está en ejecución. Ejecuta primero docker compose up -d.' }

Write-Host '==> Deteniendo servicios que usan las bases de datos'
& docker compose stop web keycloak
if ($LASTEXITCODE -ne 0) { throw 'No se pudieron detener web y keycloak.' }

try {
    foreach ($database in @($AppDbName, $KeycloakDbName)) {
        Write-Host "==> Restaurando $database"
        Get-Content -LiteralPath (Join-Path $BackupDirectory "$database.sql") -Raw | & docker compose exec -T db psql --username=$DbUser --dbname=$database --set ON_ERROR_STOP=1
        if ($LASTEXITCODE -ne 0) { throw "Falló psql al restaurar $database." }
    }
} finally {
    Write-Host '==> Iniciando servicios restaurados'
    & docker compose start keycloak web
}

Write-Host 'Restauración completada. No ejecutes seed_data después de restaurar este respaldo.'
