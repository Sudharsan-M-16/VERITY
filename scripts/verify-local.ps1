
[CmdletBinding()]
param(
    [ValidatePattern('^sha256:[a-f0-9]{64}$')][string]$DatabaseImage,
    [string]$Distro = 'FedoraLinux-42',
    [ValidatePattern('^[0-9.]+/[0-9]+$')][string]$NetworkSubnet,
    [ValidateRange(1024,65535)][int]$DbPort = 55432,
    [switch]$KeepRunning,
    [switch]$UsePackagedBuild,
    [ValidateRange(1,64)][int]$HttpBatch = 1,
    [ValidateRange(1,32)][int]$WorkerBatch = 1,
    [switch]$DatabaseVerify,
    [string]$InputDirectory,
    [switch]$ProfileRun,
    [ValidateRange(1024,65535)][int]$HttpPort = 58080,
    [switch]$Durability,
    [ValidateRange(0,100000)][int]$SmokePayments = 0,
    [ValidateRange(0,2147483647)][int]$SmokeSeed = 42,
    [ValidateRange(1,16)][int]$SmokeClients = 1,
    [ValidateRange(1,21600)][Nullable[int]]$CompletionTimeoutSeconds,
    [ValidateRange(1,8)][int]$WorkerCount = 2,
    [ValidateSet('calibration','sustained')][string]$Pilot,
    [switch]$FinancialFixturesOnly
)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot/wsl-lifetime.ps1"
$lifetime = $null
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    if ($Pilot -and (!$DatabaseImage -or !$NetworkSubnet -or !$UsePackagedBuild -or $KeepRunning -or
            $Durability -or $SmokePayments -or $FinancialFixturesOnly -or $DbPort -eq $HttpPort)) {
        throw 'The pilot requires a pinned image, verified subnet, distinct ports and a packaged build in a dedicated run.'
    }
    if ($FinancialFixturesOnly -and ($UsePackagedBuild -or (Test-Path 'target'))) {
        throw 'Financial fixtures need a fresh source directory without target. Use a new archive to preserve earlier evidence.'
    }
    $lifetime = Start-VerityWslLifetime $Distro
    $project = 'verity-check-' + [guid]::NewGuid().ToString('N').Substring(0,10)
    $run = ".local/$project"
    New-Item -ItemType Directory -Path "$run/docker" | Out-Null
    $env:VERITY_BOOTSTRAP_PASSWORD = [guid]::NewGuid().ToString('N')
    $env:VERITY_MIGRATION_PASSWORD = [guid]::NewGuid().ToString('N')
    $env:VERITY_DB_PASSWORD = [guid]::NewGuid().ToString('N')
    $env:VERITY_INGEST_PASSWORD = [guid]::NewGuid().ToString('N')
    $env:VERITY_AUDIT_PASSWORD = [guid]::NewGuid().ToString('N')
    $variables = 'VERITY_BOOTSTRAP_PASSWORD:VERITY_MIGRATION_PASSWORD:VERITY_DB_PASSWORD:VERITY_INGEST_PASSWORD:VERITY_AUDIT_PASSWORD'
    $env:WSLENV = if ($env:WSLENV) { "$($env:WSLENV):$variables" } else { $variables }
    $override = "$run/compose.override.yml"
    @"
services:
  db:
    ports:
      - "127.0.0.1:${DbPort}:5432"
"@ | Set-Content -LiteralPath $override
    if ($DatabaseImage) {
        Add-Content -LiteralPath $override "    image: $DatabaseImage`n    pull_policy: never"
    }
    if ($ProfileRun) {
        Add-Content -LiteralPath $override '    command: ["postgres", "-c", "shared_preload_libraries=pg_stat_statements", "-c", "track_io_timing=on"]'
    }
    if ($NetworkSubnet) {
        @"
networks:
  default:
    ipam:
      config:
        - subnet: $NetworkSubnet
"@ | Add-Content -LiteralPath $override
    }
    $wslRoot = (wsl -d $Distro -- pwd).Trim()
    if ($LASTEXITCODE) { throw 'Cannot resolve the workspace in WSL' }
    function Invoke-DbCompose {
        wsl -d $Distro -- env "DOCKER_CONFIG=$wslRoot/$run/docker" docker compose -p $project -f compose.yml -f $override @args
        if ($LASTEXITCODE) { throw "Compose operation failed for $project" }
    }
    $env:VERITY_IT_ADMIN_JDBC_URL = "jdbc:postgresql://127.0.0.1:$DbPort/postgres"
    $env:VERITY_JDBC_URL = "jdbc:postgresql://127.0.0.1:$DbPort/verity"
    $primaryFailure = $null
    try {
        Invoke-DbCompose up -d --wait db
        if ($DatabaseImage) {
            $actualDb = wsl -d $Distro -- docker inspect --format '{{.Image}}' "$project-db-1"
            if ($LASTEXITCODE -or $actualDb -cne $DatabaseImage) { throw 'Database image mismatch' }
            "db|$actualDb" | Tee-Object "$run/database-image.txt"
        }
        if ($UsePackagedBuild) {
            $jar = Get-FileHash 'target/verity-0.1.0-SNAPSHOT.jar' -Algorithm SHA256
            "Using existing packaged artifact SHA-256 $($jar.Hash)" | Tee-Object -FilePath "$run/package.txt"
        } elseif ($FinancialFixturesOnly) {
            & "$PSScriptRoot/verify-financial-fixtures.ps1" -RunDirectory $run
        } else {
            $started = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()
            .\mvnw.cmd -B -ntp verify 2>&1 | Tee-Object -FilePath "$run/maven-verify.log"
            if ($LASTEXITCODE) { throw 'Maven verification failed' }
            if ($env:MAVEN_ARGS -match '(?:^|\s)-D(?:it\.test|test|verity\.seed)=') {
                Write-Warning 'Scoped Maven selection. Full PostgreSQL qualification was not requested.'
            } else {
                python -B -m verify.suite_reports --since-ms $started
                if ($LASTEXITCODE) { throw 'Missing, skipped or incomplete qualification reports' }
            }
        }
        if ($Pilot) {
            python -B -m bench.pilot $Pilot $project $Distro $HttpPort
            if ($LASTEXITCODE) { throw 'Pilot failed. Preserve the run directory and inspect the recorded observations.' }
        } elseif ($Durability -or $SmokePayments -gt 0) {
            if ($lifetime.HasExited) { throw 'WSL lifetime ended before durability verification' }
            $timeoutOption = @{}
            if ($null -ne $CompletionTimeoutSeconds) { $timeoutOption.CompletionTimeoutSeconds = $CompletionTimeoutSeconds }
            & "$PSScriptRoot/verify-durability.ps1" -Project $project -Distro $Distro -ComposeOverride $override -HttpPort $HttpPort -SmokePayments $SmokePayments -SmokeSeed $SmokeSeed -SmokeClients $SmokeClients -WorkerCount $WorkerCount -ProfileRun:$ProfileRun -HttpBatch $HttpBatch -WorkerBatch $WorkerBatch -DatabaseVerify:$DatabaseVerify -InputDirectory $InputDirectory @timeoutOption |
                Tee-Object -FilePath "$run/durability.log"
        }
    } catch {
        $primaryFailure = $_
        throw
    } finally {
        # A failing --wait can leave a running database behind. Stop only the
        # database of this invocation's unique project. Retain the volume.
        if (!$KeepRunning) {
            try {
                Invoke-DbCompose stop db
            } catch {
                if (!$primaryFailure) { throw }
                Write-Warning "Also failed to stop the disposable database for $project. Check that project before reusing port $DbPort."
            }
        }
    }
} finally {
    Pop-Location
    Stop-VerityWslLifetime $lifetime
}
