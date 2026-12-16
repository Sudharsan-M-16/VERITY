[CmdletBinding()]
param(
    [string]$Distro = 'FedoraLinux-42',
    [ValidatePattern('^[0-9.]+/[0-9]+$')][string]$NetworkSubnet,
    [ValidateRange(1024,65535)][int]$ApiPort = 58084,
    [ValidateRange(1024,65535)][int]$GrafanaPort = 53000,
    [ValidatePattern('^sha256:[a-f0-9]{64}$')][string]$ApplicationImage,
    [ValidatePattern('^sha256:[a-f0-9]{64}$')][string]$DatabaseImage,
    [ValidatePattern('^sha256:[a-f0-9]{64}$')][string]$GrafanaImage
)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot/wsl-lifetime.ps1"
$lifetime = $null
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    $lifetime = Start-VerityWslLifetime $Distro
    $project = 'verity-observe-' + [guid]::NewGuid().ToString('N').Substring(0,10)
    $run = ".local/$project"
    New-Item -ItemType Directory -Path "$run/docker" | Out-Null
    $passwords = @('VERITY_BOOTSTRAP_PASSWORD','VERITY_MIGRATION_PASSWORD','VERITY_DB_PASSWORD',
                   'VERITY_INGEST_PASSWORD','VERITY_AUDIT_PASSWORD','VERITY_MONITOR_PASSWORD','VERITY_GRAFANA_PASSWORD',
                   'VERITY_ANALYST_PASSWORD','VERITY_REVIEWER_PASSWORD')
    foreach ($name in $passwords) {
        [Environment]::SetEnvironmentVariable($name,[guid]::NewGuid().ToString('N'),'Process')
    }
    $env:VERITY_HTTP_PORT = $ApiPort
    $env:VERITY_GRAFANA_PORT = $GrafanaPort
    $env:VERITY_MONITOR_SECRET_FILE = "./$run/monitor-password"
    [IO.File]::WriteAllText($env:VERITY_MONITOR_SECRET_FILE, $env:VERITY_MONITOR_PASSWORD)
    $variables = ($passwords + @('VERITY_HTTP_PORT','VERITY_GRAFANA_PORT','VERITY_MONITOR_SECRET_FILE')) -join ':'
    $env:WSLENV = if ($env:WSLENV) { "$($env:WSLENV):$variables" } else { $variables }
    $wslRoot = (wsl -d $Distro -- pwd).Trim()
    $files = @('-f','compose.yml','-f','compose.observability.yml')
    if ($NetworkSubnet) {
        @"
networks:
  default:
    ipam:
      config:
        - subnet: $NetworkSubnet
"@ | Set-Content "$run/network.yml"
        $files += @('-f',"$run/network.yml")
    }
    if ($GrafanaImage -and !$ApplicationImage) { throw 'Grafana override requires pinned application and database' }
    if ([bool]$ApplicationImage -ne [bool]$DatabaseImage) { throw 'Supply both immutable image IDs' }
    if ($ApplicationImage) {
        $images = @{api=$ApplicationImage; worker=$ApplicationImage; migrate=$ApplicationImage; db=$DatabaseImage}
        if ($GrafanaImage) { $images['grafana'] = $GrafanaImage }
        'services:' | Set-Content "$run/images.yml"
        foreach ($service in $images.Keys) {
            Add-Content "$run/images.yml" "  ${service}:`n    image: $($images[$service])`n    pull_policy: never"
        }
        $files += @('-f',"$run/images.yml")
    }
    function Invoke-MonitorCompose {
        wsl -d $Distro -- env "DOCKER_CONFIG=$wslRoot/$run/docker" docker compose -p $project @files @args
        if ($LASTEXITCODE) { throw "Compose failure in $project" }
    }
    function Basic([string]$Name, [string]$Password) {
        return @{ Authorization = 'Basic ' + [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes("${Name}:$Password")) }
    }
    $api = "http://127.0.0.1:$ApiPort"
    $grafana = "http://127.0.0.1:$GrafanaPort"
    try {
        if ($ApplicationImage) {
            Invoke-MonitorCompose up -d --no-build --pull never --wait *> "$run/compose.log"
            foreach ($service in $images.Keys) {
                $actual = wsl -d $Distro -- docker inspect --format '{{.Image}}' "$project-$service-1"
                if ($LASTEXITCODE -or $actual -cne $images[$service]) { throw "Unexpected image for $service" }
                "$service|$actual" | Tee-Object "$run/images.txt" -Append
            }
        } else {
            Invoke-MonitorCompose up -d --build --wait *> "$run/compose.log"
        }
        $lastProbe = "Health not UP"
        $ready = $false
        for ($i = 0; $i -lt 60; $i++) {
            try {
                $ready = (Invoke-RestMethod "$api/actuator/health" -TimeoutSec 2).status -eq 'UP'
                if ($ready) { break }
            } catch {
                $lastProbe = "Query failed ($($_.Exception.GetType().Name), HTTP $([int]$_.Exception.Response.StatusCode))"
            }
            Start-Sleep -Seconds 1
        }
        if (!$ready) { throw "API not ready. $lastProbe. See $run/compose.log" }
        python simulator/golden.py "$run/sources"
        if ($LASTEXITCODE) { throw 'Golden source generation failed' }
        python scripts/demo.py "$run/sources" --url $api | Tee-Object "$run/golden.json"
        if ($LASTEXITCODE) { throw 'Golden smoke failed' }
        python scripts/demo_adjustment.py --url $api | Tee-Object "$run/adjustment.json"
        if ($LASTEXITCODE) { throw 'Adjustment smoke failed' }
        python scripts/demo_recommendations.py --url $api | Tee-Object "$run/recommendation.json"
        if ($LASTEXITCODE) { throw 'Recommendation smoke failed' }
        $invariants = Get-Content verify/invariants.sql -Raw |
            wsl -d $Distro -- env "DOCKER_CONFIG=$wslRoot/$run/docker" docker compose -p $project @files exec -T db psql -X -A -t -q -U verity_bootstrap -d verity
        if ($LASTEXITCODE -or @($invariants).Count -ne 8 -or @($invariants | Where-Object { $_ -notmatch '\|0$' }).Count) {
            throw 'SQL invariants failed after the worked demonstrations'
        }
        $invariants | Tee-Object "$run/sql-invariants.txt"
        $auditor = Basic 'auditor' $env:VERITY_AUDIT_PASSWORD
        if ((Invoke-WebRequest "$api/actuator/prometheus" -Headers $auditor -SkipHttpErrorCheck).StatusCode -ne 403) {
            throw 'An auditor accessed the monitor endpoint'
        }
        $admin = Basic 'admin' $env:VERITY_GRAFANA_PASSWORD
        $proxy = "$grafana/api/datasources/proxy/uid/verity-prometheus/api/v1/query"
        $scraped = $false
        $lastProbe = "No response"
        for ($i = 0; $i -lt 60; $i++) {
            if ($lifetime.HasExited) { throw 'WSL exited before monitoring verification' }
            try {
                $data = Invoke-RestMethod "${proxy}?query=verity_queue_items" -Headers $admin -TimeoutSec 3
                $adjustments = Invoke-RestMethod "${proxy}?query=verity_payout_adjustment_records" -Headers $admin -TimeoutSec 3
                $done = $data.data.result | Where-Object { $_.metric.state -eq 'DONE' }
                $scraped = $null -ne $done -and [int]$done.value[1] -eq 14 -and
                    [int]$adjustments.data.result[0].value[1] -eq 1
                $lastProbe = "DONE=$($done.value[1]) adjustments=$($adjustments.data.result[0].value[1])"
                if ($scraped) { break }
            } catch {
                $lastProbe = "Query failed ($($_.Exception.GetType().Name), HTTP $([int]$_.Exception.Response.StatusCode))"
            }
            Start-Sleep -Seconds 1
        }
        if (!$scraped) { throw "Prometheus did not expose fourteen DONE events and one adjustment. $lastProbe. See $run" }
        $data | ConvertTo-Json -Depth 12 | Set-Content "$run/prometheus-result.json"
        # Record only public component metadata. Never persist Grafana settings or credentials.
        $plugins = foreach ($core in 1,0) {
            $listed = Invoke-RestMethod "$grafana/api/plugins?core=$core" -Headers $admin -TimeoutSec 10
            foreach ($plugin in $listed) {
                if (!$plugin.id -or $plugin.enabled -isnot [bool]) { throw 'Invalid plugin inventory response' }
                [pscustomobject]@{ id=$plugin.id; type=$plugin.type; core=[bool]$core
                    enabled=$plugin.enabled; version=$plugin.info.version; signature=$plugin.signature }
            }
        }
        if (!$plugins -or ($plugins | Group-Object id | Where-Object Count -ne 1)) {
            throw 'Empty or overlapping plugin inventory'
        }
        $plugins | Sort-Object id | ConvertTo-Json | Set-Content "$run/plugins.json"
        $enabled = @($plugins | Where-Object { $_.core -and $_.enabled } | ForEach-Object { $_.id })
        if ($plugins | Where-Object { !$_.core }) {
            throw 'Non-core Grafana plugin present. Review its provenance before qualification.'
        }
        $sources = Invoke-RestMethod "$grafana/api/datasources" -Headers $admin -TimeoutSec 10
        if ($sources.Count -ne 1 -or $sources[0].type -cne 'prometheus' -or
            $sources[0].uid -cne 'verity-prometheus' -or $sources[0].url.TrimEnd('/') -cne 'http://prometheus:9090') {
            throw 'Unexpected monitoring datasource'
        }
        $dashboard = Invoke-RestMethod "$grafana/api/dashboards/uid/verity-operations" -Headers $admin
        foreach ($panel in $dashboard.dashboard.panels) {
            if ($panel.type -cnotin $enabled -or $panel.datasource.type -cnotin $enabled -or
                    $panel.datasource.uid -cne 'verity-prometheus') {
                throw 'Panel has an unexpected datasource or plugin'
            }
        }
        if ($dashboard.dashboard.panels.Count -ne 8) { throw 'Grafana dashboard did not provision correctly' }
        $targets = @($dashboard.dashboard.panels | ForEach-Object { $_.targets } | ForEach-Object { $_.expr })
        foreach ($queryName in 'verity_queue_oldest_pending_seconds','verity_queue_lock_deferred') {
            if ($targets -cnotcontains $queryName) { throw "Dashboard missing $queryName" }
        }
        $monitor = Basic 'monitor' $env:VERITY_MONITOR_PASSWORD
        $metrics = Invoke-WebRequest "$api/actuator/prometheus" -Headers $monitor
        $samples = @($metrics.Content -split "\n" |
            Where-Object { $_ -match '^(verity_|hikaricp_connections_|http_server_requests_seconds_count\{.*uri="/api/v1/events")' })
        foreach ($series in @('hikaricp_connections_pending','hikaricp_connections_acquire_seconds_count',
                'hikaricp_connections_acquire_seconds_sum','http_server_requests_seconds_count',
                'verity_queue_items','verity_payout_decision_records',
                'verity_queue_oldest_pending_seconds','verity_queue_lock_deferred')) {
            if (!($samples -match "^$series(\{| )")) { throw "Missing live metric $series" }
        }
        if ($samples -match '(?i)(tenant|eventId|paymentRef|payoutRef|principal|username|email)=|demo-merchant-|[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-') {
            throw 'Unexpected identity in metric sample'
        }
        $samples | Set-Content "$run/metric-samples.txt"
        "PASS: fourteen queue completions and one adjustment reached Prometheus, Grafana loaded eight panels, and auditor scraping was denied."
        "Evidence: $run"
    } finally {
        Invoke-MonitorCompose stop *> "$run/stop.log"
    }
} finally {
    Pop-Location
    Stop-VerityWslLifetime $lifetime
}
