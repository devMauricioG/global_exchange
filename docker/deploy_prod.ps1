# Despliegue reproducible de producción (SCRUM-148).
[CmdletBinding()]
param(
    [string]$EnvFile = '.env.prod',
    [switch]$SkipSeed,
    [ValidateRange(1, 300)]
    [int]$HealthcheckAttempts = 30,
    [ValidateRange(1, 60)]
    [int]$HealthcheckInterval = 2
)

$ErrorActionPreference = 'Stop'
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $ProjectRoot
$EnvPath = Join-Path $ProjectRoot $EnvFile

if (-not (Test-Path -LiteralPath $EnvPath -PathType Leaf)) {
    throw "No existe $EnvFile. Creelo a partir de .env.prod.example."
}

Get-Content -LiteralPath $EnvPath | ForEach-Object {
    $line = $_.Trim()
    if (-not $line -or $line.StartsWith('#')) { return }
    if ($line -notmatch '^(?<name>[A-Za-z_][A-Za-z0-9_]*)=(?<value>.*)$') {
        throw "Línea inválida en ${EnvFile}: $line"
    }
    $value = $Matches.value.Trim()
    if ($value.Length -ge 2 -and (($value.StartsWith('"') -and $value.EndsWith('"')) -or ($value.StartsWith("'") -and $value.EndsWith("'")))) {
        $value = $value.Substring(1, $value.Length - 2)
    }
    [Environment]::SetEnvironmentVariable($Matches.name, $value, 'Process')
}

foreach ($requiredVariable in 'DB_PASSWORD', 'SECRET_KEY') {
    if ([string]::IsNullOrWhiteSpace([Environment]::GetEnvironmentVariable($requiredVariable, 'Process'))) {
        throw "$requiredVariable es obligatorio en $EnvFile."
    }
}

$Compose = @('compose', '--env-file', $EnvPath, '-f', 'docker-compose.prod.yml')
$KeycloakRealm = if ($env:KEYCLOAK_REALM) { $env:KEYCLOAK_REALM } else { 'GlobalExchangeRealm' }

function Invoke-Compose {
    param([Parameter(ValueFromRemainingArguments = $true)][string[]]$Arguments)
    & docker @Compose @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Falló docker compose $($Arguments -join ' ')" }
}

function Require-Docker {
    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) { throw 'Docker no está instalado o no está disponible en PATH.' }
    & docker info | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Docker no está en ejecución.' }
    Invoke-Compose -Arguments @('version') | Out-Null
}

function Show-ServiceLogsAndFail([string]$Service, [string]$Message) {
    Write-Error $Message
    & docker @Compose logs --tail 100 $Service
    throw $Message
}

function Wait-ServiceContainer([string]$Service) {
    for ($attempt = 1; $attempt -le $HealthcheckAttempts; $attempt++) {
        $container = (& docker @Compose ps -q $Service).Trim()
        if ($container -and (docker inspect --format '{{.State.Status}}' $container).Trim() -eq 'running') { return }
        Start-Sleep -Seconds $HealthcheckInterval
    }
    Show-ServiceLogsAndFail $Service "El contenedor $Service no quedó en ejecución."
}

function Wait-HttpEndpoint([string]$Service, [string]$Uri) {
    for ($attempt = 1; $attempt -le $HealthcheckAttempts; $attempt++) {
        try { Invoke-WebRequest -Uri $Uri -UseBasicParsing -TimeoutSec 5 | Out-Null; return } catch { Start-Sleep -Seconds $HealthcheckInterval }
    }
    Show-ServiceLogsAndFail $Service "El servicio $Service no respondió en $Uri."
}

Require-Docker
Write-Host '==> Construyendo e iniciando servicios de producción'
Invoke-Compose -Arguments @('up', '-d', '--build')
foreach ($service in 'db', 'mailpit', 'keycloak', 'web') { Wait-ServiceContainer $service }

Write-Host '==> Aplicando migraciones'
Invoke-Compose -Arguments @('exec', '-T', 'web', 'python', 'manage.py', 'migrate', '--noinput')
if ($SkipSeed) {
    Write-Host '==> Se omitió la carga de catálogos operativos (-SkipSeed)'
} else {
    Write-Host '==> Cargando catálogos operativos seguros'
    Invoke-Compose -Arguments @('exec', '-T', 'web', 'python', 'manage.py', 'seed_operational_data')
}

Write-Host '==> Verificando disponibilidad operativa'
Invoke-Compose -Arguments @('exec', '-T', 'db', 'pg_isready', '-U', $env:DB_USER, '-d', $env:DB_NAME)
Invoke-Compose -Arguments @('exec', '-T', 'web', 'python', 'manage.py', 'check', '--deploy')
Wait-HttpEndpoint 'mailpit' 'http://localhost:8025/api/v1/info'
Wait-HttpEndpoint 'keycloak' "http://localhost:8080/realms/$KeycloakRealm/.well-known/openid-configuration"
Wait-HttpEndpoint 'web' 'http://localhost:8000/'
Invoke-Compose -Arguments @('ps')
Write-Host 'Despliegue de producción completado.'
