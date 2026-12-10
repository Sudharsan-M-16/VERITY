[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidatePattern('^[0-9.]+/[0-9]+$')][string]$NetworkSubnet,
    [ValidateRange(1024,65535)][int]$HttpPort = 58167,
    [string]$Distro = 'FedoraLinux-42'
)
$ErrorActionPreference = 'Stop'
Push-Location (Split-Path -Parent $PSScriptRoot)
$project = 'verity-console-' + [guid]::NewGuid().ToString('N').Substring(0,10)
$run = ".local/$project"
$passwords = @('VERITY_BOOTSTRAP_PASSWORD','VERITY_MIGRATION_PASSWORD','VERITY_DB_PASSWORD',
    'VERITY_INGEST_PASSWORD','VERITY_AUDIT_PASSWORD','VERITY_ANALYST_PASSWORD','VERITY_REVIEWER_PASSWORD',
    'VERITY_SECOND_AUDIT_PASSWORD','VERITY_ADMIN_PASSWORD')
$options = $passwords + @('VERITY_CONSOLE_ENABLED','VERITY_HTTP_PORT','VERITY_REQUIRE_SIGNED_INGEST',
    'VERITY_SIGNING_KEYS','VERITY_CONSOLE_TEST_CONTAINER','VERITY_CONSOLE_TEST_DISTRO','VERITY_CONSOLE_TEST_PROJECT')
$previous = @{}
foreach ($name in $options + 'WSLENV') { $previous[$name] = [Environment]::GetEnvironmentVariable($name,'Process') }
function Invoke-ConsoleCompose {
    wsl -d $Distro -- docker compose -p $project -f compose.yml -f "$run/network.yml" @args
    if ($LASTEXITCODE) { throw "Compose failed for $project" }
}
try {
    New-Item -ItemType Directory -Path $run | Out-Null
    foreach ($name in $passwords) { [Environment]::SetEnvironmentVariable($name,[guid]::NewGuid().ToString('N'),'Process') }
    $env:VERITY_CONSOLE_ENABLED = 'true'
    $env:VERITY_REQUIRE_SIGNED_INGEST = 'false'
    $env:VERITY_HTTP_PORT = "$HttpPort"
    $demoKey = [Convert]::ToBase64String([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))
    $otherKey = [Convert]::ToBase64String([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))
    $env:VERITY_SIGNING_KEYS = "console-bank:demo-merchant-01:BANK:${demoKey};other-bank:demo-merchant-02:BANK:${otherKey}"
    $env:VERITY_CONSOLE_TEST_CONTAINER = "$project-db-1"
    $env:VERITY_CONSOLE_TEST_DISTRO = $Distro
    $env:VERITY_CONSOLE_TEST_PROJECT = $project
    $env:WSLENV = (@($previous.WSLENV) + $options | Where-Object { $_ }) -join ':'
    @"
networks:
  default:
    ipam:
      config:
        - subnet: $NetworkSubnet
"@ | Set-Content -LiteralPath "$run/network.yml"
    "Evidence: $run"
    Invoke-ConsoleCompose up -d --build --wait *> "$run/compose.log"
    $url = "http://127.0.0.1:$HttpPort"
    $ready = $false
    for ($i=0; $i -lt 45; $i++) {
        try { $ready = (Invoke-RestMethod "$url/actuator/health" -TimeoutSec 2).status -eq 'UP' } catch {}
        if ($ready) { break }
        Start-Sleep -Seconds 1
    }
    if (!$ready) { throw 'Console API is unavailable' }
    node verify/console-browser.cjs $url $run
    if ($LASTEXITCODE) { throw 'Browser workflow failed' }
    $counts = Get-Content verify/invariants.sql -Raw |
        wsl -d $Distro -- docker exec -i "$project-db-1" psql -XAtq -v ON_ERROR_STOP=1 -U verity_bootstrap -d verity
    if ($LASTEXITCODE -or @($counts).Count -ne 8 -or @($counts | Where-Object { $_ -notmatch '\|0$' }).Count) {
        throw 'PostgreSQL invariants failed'
    }
    $counts | Tee-Object "$run/sql-invariants.txt"
} finally {
    if (Test-Path "$run/network.yml") {
        try { Invoke-ConsoleCompose stop *> "$run/stop.log" } catch { Write-Warning $_ }
    }
    foreach ($name in $options + 'WSLENV') { [Environment]::SetEnvironmentVariable($name,$previous[$name],'Process') }
    Pop-Location
}
