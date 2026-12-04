[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$InputDirectory,
    [string]$Distro = 'FedoraLinux-42',
    [ValidatePattern('^[0-9.]+/[0-9]+$')][string]$NetworkSubnet,
    [ValidateRange(1024,65535)][int]$HttpPort = 58087,
    [ValidateRange(1,64)][int]$HttpBatch = 64,
    [ValidateRange(1,32)][int]$WorkerBatch = 8,
    [ValidateRange(1,8)][int]$Workers = 2,
    [ValidateRange(1,16)][int]$Clients = 8,
    [ValidateSet("read_committed","serializable")][string]$Isolation = "read_committed"
)
$ErrorActionPreference = 'Stop'
Push-Location (Split-Path -Parent $PSScriptRoot)
$sampler = $null
try {
    $inputPath = (Resolve-Path -LiteralPath $InputDirectory).Path
    $manifest = Get-Content "$inputPath/manifest.json" -Raw | ConvertFrom-Json
    $project = 'verity-check-' + [guid]::NewGuid().ToString('N').Substring(0,10)
    $run = ".local/$project-workload"
    New-Item -ItemType Directory -Path "$run/docker" | Out-Null
    $passwords = @('VERITY_BOOTSTRAP_PASSWORD','VERITY_MIGRATION_PASSWORD','VERITY_DB_PASSWORD',
                   'VERITY_INGEST_PASSWORD','VERITY_AUDIT_PASSWORD')
    foreach ($name in $passwords) {
        [Environment]::SetEnvironmentVariable($name,[guid]::NewGuid().ToString('N'),'Process')
    }
    $env:VERITY_HTTP_PORT = $HttpPort
    $env:VERITY_WORKER_BATCH_SIZE = $WorkerBatch
    $env:VERITY_WORKER_ISOLATION = $Isolation
    $variables = ($passwords + @('VERITY_HTTP_PORT','VERITY_WORKER_BATCH_SIZE','VERITY_WORKER_ISOLATION')) -join ':'
    $env:WSLENV = if ($env:WSLENV) { "$($env:WSLENV):$variables" } else { $variables }
    $composeFiles = @('-f','compose.yml')
    if ($NetworkSubnet) {
        @"
networks:
  default:
    ipam:
      config:
        - subnet: $NetworkSubnet
"@ | Set-Content -LiteralPath "$run/network.yml"
        $composeFiles += @('-f',"$run/network.yml")
    }
    $wslRoot = (wsl -d $Distro -- pwd).Trim()
    function Invoke-WorkloadCompose {
        wsl -d $Distro -- env "DOCKER_CONFIG=$wslRoot/$run/docker" docker compose @composeFiles -p $project @args
        if ($LASTEXITCODE) { throw "Compose failure in $project" }
    }
    function Export-WorkloadSql([string]$File) {
        Get-Content -LiteralPath $File -Raw |
            wsl -d $Distro -- docker exec -i "$project-db-1" psql -XAtq -U verity_bootstrap -d verity -v "prefix=bench-$($manifest.seed)-"
        if ($LASTEXITCODE) { throw "Workload SQL failed: $File" }
    }
    [pscustomobject]@{ project=$project; input=$manifest; http_batch=$HttpBatch; worker_batch=$WorkerBatch
        workers=$Workers; clients=$Clients; worker_isolation=$Isolation; distro=$Distro; api_port=$HttpPort } |
        ConvertTo-Json -Depth 8 | Set-Content "$run/configuration.json"
    "Evidence: $run"
    $url = "http://127.0.0.1:$HttpPort"
    try {
        Invoke-WorkloadCompose up -d --build --wait --scale "worker=$Workers" *> "$run/compose.log"
        $ready = $false
        for ($i=0; $i -lt 45; $i++) {
            try { $ready = (Invoke-RestMethod "$url/actuator/health" -TimeoutSec 2).status -eq 'UP' } catch {}
            if ($ready) { break }
            Start-Sleep -Seconds 1
        }
        if (!$ready) { throw "Workload API is unavailable. See $run/compose.log" }
        python simulator/golden.py "$run/sources"
        if ($LASTEXITCODE) { throw 'Golden source generation failed' }
        python scripts/demo.py "$run/sources" --url $url | Tee-Object "$run/golden.json"
        if ($LASTEXITCODE) { throw 'Golden verification failed' }
        $sampler = Start-Job -ArgumentList (Get-Location).Path,$Distro,$project,$run,$Workers -ScriptBlock {
            param($Root,$Distribution,$ProjectName,$Output,$WorkerTotal)
            Set-Location -LiteralPath $Root
            $containers = @("$ProjectName-db-1","$ProjectName-api-1") +
                @(1..$WorkerTotal | ForEach-Object { "$ProjectName-worker-$_" })
            while ($true) {
                [DateTimeOffset]::UtcNow.ToString('o') | Add-Content "$Output/container-samples.log"
                wsl -d $Distribution -- docker stats --no-stream @containers | Add-Content "$Output/container-samples.log"
                Start-Sleep -Seconds 25
            }
        }
        python bench/run.py $inputPath "$run/oracle" --url $url --clients $Clients --http-batch $HttpBatch --database-container "$project-db-1" --distro $Distro
        if ($LASTEXITCODE) { throw 'Workload oracle verification failed' }
        $counts = @(Export-WorkloadSql 'verify/invariants.sql')
        $counts | Tee-Object "$run/oracle/sql-invariants.txt"
        if ($counts.Count -ne 8 -or @($counts | Where-Object { $_ -match '\|0$' }).Count -ne 8) {
            throw 'One or more SQL invariants failed'
        }
        $timing = Export-WorkloadSql 'verify/workload-metrics.sql'
        $timing | Tee-Object "$run/oracle/durable-timings.json"
        $stats = $timing | ConvertFrom-Json
        if ($stats.payout_samples -ne $manifest.payout_count -or $stats.negative_last_receipt_samples -ne 0) {
            throw 'Incomplete durable timing samples'
        }
        Export-WorkloadSql 'verify/workload-payments.sql' | Set-Content -Encoding utf8 "$run/oracle/payment-projection.ndjson"
        python verify/compare_payments.py $inputPath "$run/oracle/payment-projection.ndjson" |
            Tee-Object "$run/oracle/payment-verification.json"
        if ($LASTEXITCODE) { throw 'Exact payment oracle verification failed' }
        "PASS: workload matched the oracle and SQL invariants. Evidence: $run"
    } finally {
        if ($null -ne $sampler) {
            Stop-Job $sampler -ErrorAction SilentlyContinue
            Remove-Job $sampler -ErrorAction SilentlyContinue
        }
        Invoke-WorkloadCompose stop *> "$run/stop.log"
    }
} finally {
    Pop-Location
}
