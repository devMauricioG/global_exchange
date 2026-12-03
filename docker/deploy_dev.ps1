# Despliegue reproducible de desarrollo (SCRUM-148).
[CmdletBinding()]
param(
    [switch]$SkipSeed,
    [ValidateRange(1, 300)]
    [int]$HealthcheckAttempts = 30,
    [ValidateRange(1, 60)]
    [int]$HealthcheckInterval = 2
)

$ErrorActionPreference = 'Stop'
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $ProjectRoot
$Compose = @('compose')
$KeycloakRealm = if ($env:KEYCLOAK_REALM) { $env:KEYCLOAK_REALM } else { 'GlobalExchangeRealm' }
$DbUser = if ($env:DB_USER) { $env:DB_USER } else { 'postgres' }
$DbName = if ($env:DB_NAME) { $env:DB_NAME } else { 'global_exchange_db' }

function Invoke-Compose {
    param([Parameter(ValueFromRemainingArguments = $true)][string[]]$Arguments)
    & docker @Compose @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Falló docker compose $($Arguments -join ' ')" }
}

function Require-Docker {
    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
        throw 'Docker no está instalado o no está disponible en PATH.'
    }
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
        if ($container) {
            $status = (docker inspect --format '{{.State.Status}}' $container).Trim()
            if ($status -eq 'running') { return }
        }
        Start-Sleep -Seconds $HealthcheckInterval
    }
    Show-ServiceLogsAndFail $Service "El contenedor $Service no quedó en ejecución."
}

function Wait-HttpEndpoint([string]$Service, [string]$Uri) {
    for ($attempt = 1; $attempt -le $HealthcheckAttempts; $attempt++) {
        try {
            Invoke-WebRequest -Uri $Uri -UseBasicParsing -TimeoutSec 5 | Out-Null
            return
        } catch {
            Start-Sleep -Seconds $HealthcheckInterval
        }
    }
    Show-ServiceLogsAndFail $Service "El servicio $Service no respondió en $Uri."
}

Require-Docker
Write-Host '==> Construyendo e iniciando servicios de desarrollo'
Invoke-Compose -Arguments @('up', '-d', '--build')
foreach ($service in 'db', 'mailpit', 'keycloak', 'web') { Wait-ServiceContainer $service }

Write-Host '==> Aplicando migraciones'
Invoke-Compose -Arguments @('exec', '-T', 'web', 'python', 'manage.py', 'migrate', '--noinput')
if ($SkipSeed) {
    Write-Host '==> Se omitió la carga de datos demo (-SkipSeed)'
} else {
    Write-Host '==> Cargando datos demo'
    Invoke-Compose -Arguments @('exec', '-T', 'web', 'python', 'manage.py', 'seed_data')
}

Write-Host '==> Verificando disponibilidad operativa'
Invoke-Compose -Arguments @('exec', '-T', 'db', 'pg_isready', '-U', $DbUser, '-d', $DbName)
Invoke-Compose -Arguments @('exec', '-T', 'web', 'python', 'manage.py', 'check')
Wait-HttpEndpoint 'mailpit' 'http://localhost:8025/api/v1/info'
Wait-HttpEndpoint 'keycloak' "http://localhost:8080/realms/$KeycloakRealm/.well-known/openid-configuration"
Wait-HttpEndpoint 'web' 'http://localhost:8000/'
Invoke-Compose -Arguments @('ps')
Write-Host 'Despliegue de desarrollo completado: http://localhost:8000'
