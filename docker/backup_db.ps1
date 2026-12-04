[CmdletBinding()]
param(
    [string]$OutputDirectory
)

$ErrorActionPreference = 'Stop'
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $ProjectRoot

$DbUser = if ($env:DB_USER) { $env:DB_USER } else { 'postgres' }
$AppDbName = if ($env:DB_NAME) { $env:DB_NAME } else { 'global_exchange_db' }
$KeycloakDbName = if ($env:KEYCLOAK_DB_NAME) { $env:KEYCLOAK_DB_NAME } else { 'keycloak_db' }
if (-not $OutputDirectory) {
    $OutputDirectory = Join-Path $PSScriptRoot (Join-Path 'backups' (Get-Date -Format 'yyyyMMdd-HHmmss'))
}

function Invoke-Compose {
    param([Parameter(ValueFromRemainingArguments = $true)][string[]]$Arguments)
    & docker compose @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Falló docker compose $($Arguments -join ' ')" }
}

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) { throw 'Docker no está instalado o no está disponible en PATH.' }
& docker info | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'Docker no está en ejecución.' }
Invoke-Compose -Arguments @('version') | Out-Null
Invoke-Compose -Arguments @('ps', '--status', 'running', '-q', 'db') | Out-Null
$dbContainer = (& docker compose ps --status running -q db).Trim()
if (-not $dbContainer) { throw 'El contenedor de base de datos no está en ejecución. Ejecuta primero docker compose up -d.' }

New-Item -ItemType Directory -Force -Path $OutputDirectory | Out-Null
foreach ($database in @($AppDbName, $KeycloakDbName)) {
    $target = Join-Path $OutputDirectory "$database.sql"
    Write-Host "==> Generando respaldo de $database"
    & docker compose exec -T db pg_dump --username=$DbUser --dbname=$database --clean --if-exists --no-owner --no-privileges | Set-Content -LiteralPath $target -Encoding utf8NoBOM
    if ($LASTEXITCODE -ne 0) { throw "Falló pg_dump para $database." }
}

@(
    "Fecha UTC: $((Get-Date).ToUniversalTime().ToString('o'))"
    "Base aplicación: $AppDbName.sql"
    "Base Keycloak: $KeycloakDbName.sql"
) | Set-Content -LiteralPath (Join-Path $OutputDirectory 'README.txt') -Encoding utf8NoBOM
Write-Host "Respaldo creado en: $OutputDirectory"
