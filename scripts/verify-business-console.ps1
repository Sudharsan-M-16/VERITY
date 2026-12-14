#requires -Version 7.0
# Synthetic business workflows only. Use the separate release gates for identity and policy.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidatePattern('^[0-9a-f]{40}$')][string]$ReleaseRevision,
    [Parameter(Mandatory)][ValidatePattern('^sha256:[0-9a-f]{64}$')][string]$ReleaseImage,
    [Parameter(Mandatory)][ValidatePattern('^sha256:[0-9a-f]{64}$')][string]$DatabaseImage,
    [Parameter(Mandatory)][ValidatePattern('^[0-9.]+/[0-9]+$')][string]$NetworkSubnet,
    [Parameter(Mandatory)][ValidateRange(1024,65535)][int]$HttpPort,
    [ValidateRange(1024,65535)][int]$GrafanaPort,
    [ValidatePattern('^sha256:[0-9a-f]{64}$')][string]$GrafanaImage,
    [string]$Distro = 'FedoraLinux-42'
)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot/wsl-lifetime.ps1"
$project = 'verity-business-' + [guid]::NewGuid().ToString('N').Substring(0,10)
$run = ".local/$project"
$lifetime = $null
$previous = @{}
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    if (!(Test-Path '.local/v20-browser/node_modules/playwright-core/package.json')) {
        throw 'Install the console verifier prerequisites in docs/design/enterprise-console.md first.'
    }
    $lifetime = Start-VerityWslLifetime $Distro
    $root = (wsl -d $Distro -- pwd).Trim()
    if ($LASTEXITCODE) { throw 'Cannot resolve WSL workspace' }
    $tag = 'verity-local:' + $ReleaseRevision.Substring(0,7)
    $info = wsl -d $Distro -- docker image inspect $tag | ConvertFrom-Json
    if ($LASTEXITCODE -or $info.Id -cne $ReleaseImage -or
        $info.Config.Labels.'org.opencontainers.image.revision' -cne $ReleaseRevision) {
        throw 'Build the requested revision locally and check its image ID'
    }
    if ((wsl -d $Distro -- docker image inspect --format '{{.Id}}' $DatabaseImage) -cne $DatabaseImage -or $LASTEXITCODE) {
        throw 'Local PostgreSQL image unavailable'
    }
    New-Item -ItemType Directory -Path "$run/docker" | Out-Null
    "Evidence: $run"
    if ($GrafanaImage -and !$GrafanaPort) { throw 'Specify a separate Grafana port' }
    if ($GrafanaPort -eq $HttpPort) { throw 'Grafana and API must use distinct ports' }
    $variables = 'BOOTSTRAP','MIGRATION','DB','INGEST','AUDIT','ANALYST','REVIEWER','GRAFANA','MONITOR' |
        ForEach-Object { "VERITY_$($_)_PASSWORD" }
    foreach ($name in $variables) {
        $previous[$name] = [Environment]::GetEnvironmentVariable($name)
        [Environment]::SetEnvironmentVariable($name, [guid]::NewGuid().ToString('N'))
    }
    $previous['WSLENV'] = $env:WSLENV
    $env:WSLENV = (@($env:WSLENV) + $variables | Where-Object { $_ }) -join ':'
    "VERITY_CONSOLE_ENABLED=true`nVERITY_HTTP_PORT=$HttpPort" | Set-Content "$run/demo.env"
    $files = @('-f','compose.yml')
    $grafana = ''
    if ($GrafanaPort) {
        $files += @('-f','compose.observability.yml')
        [IO.File]::WriteAllText((Join-Path (Get-Location) "$run/monitor-password"), $env:VERITY_MONITOR_PASSWORD)
        "VERITY_GRAFANA_PORT=$GrafanaPort`nVERITY_MONITOR_SECRET_FILE=./$run/monitor-password" | Add-Content "$run/demo.env"
        if ($GrafanaImage) { $grafana = "  grafana: {image: '$GrafanaImage', pull_policy: never}" }
    }
    @"
services:
  db: {image: '$DatabaseImage', pull_policy: never}
  api: {image: '$tag', pull_policy: never}
  worker: {image: '$tag', pull_policy: never}
  migrate: {image: '$tag', pull_policy: never}
$grafana
networks:
  default:
    ipam:
      config:
        - subnet: $NetworkSubnet
"@ | Set-Content "$run/fixture.yml"
    function Invoke-BusinessCompose {
        wsl -d $Distro -- env "DOCKER_CONFIG=$root/$run/docker" docker compose -p $project --env-file "$run/demo.env" @files -f "$run/fixture.yml" @args
        if ($LASTEXITCODE) { throw "Compose failed for $project" }
    }
    Invoke-BusinessCompose config --quiet
    try {
        Invoke-BusinessCompose up -d --no-build --pull never --wait *> "$run/compose.log"
        foreach ($service in 'db','api','migrate','worker') {
            $expected = if ($service -eq 'db') { $DatabaseImage } else { $ReleaseImage }
            $image = wsl -d $Distro -- docker inspect --format '{{.Image}}' "$project-$service-1"
            if ($LASTEXITCODE -or $image -cne $expected) { throw "Unexpected image for $service" }
            "$service|$image" | Add-Content "$run/images.txt"
        }
        $url = "http://127.0.0.1:$HttpPort"
        python -c 'import sys; from scripts.demo import wait_for_api; wait_for_api(sys.argv[1])' $url
        if ($LASTEXITCODE) { throw 'API readiness failed' }
        node verify/business-console.cjs $url 2>&1 | Tee-Object "$run/browser.log"
        if ($LASTEXITCODE) { throw 'Business browser scenario failed' }
        if ($GrafanaPort) {
            foreach ($service in 'grafana','prometheus') {
                $image = wsl -d $Distro -- docker inspect --format '{{.Image}}' "$project-$service-1"
                if ($LASTEXITCODE -or ($service -eq 'grafana' -and $GrafanaImage -and $image -cne $GrafanaImage)) {
                    throw "Unexpected image for $service"
                }
                "$service|$image" | Add-Content "$run/images.txt"
            }
            function Confirm-QueueObservation([string]$Phase) {
                $prior = @()
                if ($Phase -eq 'restored') { $prior = @('--prior', "$run/queue-healthy.json") }
                python -m verify.queue_observation $GrafanaPort $Phase --api-port $HttpPort @prior |
                    Tee-Object "$run/queue-$Phase.json"
                if ($LASTEXITCODE) { throw "Missing $Phase queue observation" }
            }
            Confirm-QueueObservation 'healthy'
            Invoke-BusinessCompose stop db
            Confirm-QueueObservation 'interrupted'
            Invoke-BusinessCompose start db
            Confirm-QueueObservation 'restored'
            python simulator/golden.py "$run/golden"
            if ($LASTEXITCODE) { throw 'Cannot generate recovery inputs' }
            python scripts/demo.py "$run/golden" --url $url | Tee-Object "$run/after-restart.json"
            if ($LASTEXITCODE) { throw 'Recovered deployment failed the hand-calculated demo' }
        }
        $sql = Get-Content verify/invariants.sql -Raw |
            wsl -d $Distro -- docker exec -i "$project-db-1" psql -XAtq -v ON_ERROR_STOP=1 -U verity_bootstrap -d verity
        if ($LASTEXITCODE) { throw 'SQL invariant query failed' }
        $sql | Tee-Object "$run/sql-invariants.txt"
        if (@($sql | Sort-Object -Unique).Count -ne 8 -or @($sql | Where-Object { $_ -cnotmatch '^[a-z_]+\|0$' }).Count) {
            throw 'Expected eight distinct zero-violation invariant results'
        }
    } finally {
        Invoke-BusinessCompose stop *> "$run/stop.log"
    }
} finally {
    foreach ($name in $previous.Keys) { [Environment]::SetEnvironmentVariable($name, $previous[$name]) }
    Stop-VerityWslLifetime $lifetime
    Pop-Location
}
