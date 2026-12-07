
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidatePattern('^verity-check-[0-9a-f]{10}$')][string]$Project,
    [string]$Distro = 'FedoraLinux-42',
    [string]$ComposeOverride = '.local/verification-compose.yml',
    [ValidateRange(1024,65535)][int]$HttpPort = 58080,
    [ValidateRange(0,100000)][int]$SmokePayments = 0,
    [ValidateRange(0,2147483647)][int]$SmokeSeed = 42,
    [ValidateRange(1,16)][int]$SmokeClients = 1,
    [ValidateRange(1,21600)][Nullable[int]]$CompletionTimeoutSeconds,
    [ValidateRange(1,8)][int]$WorkerCount = 2,
    [ValidateRange(1,64)][int]$HttpBatch = 1,
    [ValidateRange(1,32)][int]$WorkerBatch = 1,
    [switch]$DatabaseVerify,
    [string]$InputDirectory,
    [switch]$ProfileRun
)
$ErrorActionPreference = 'Stop'
Push-Location (Split-Path -Parent $PSScriptRoot)
$api = $null
$workers = @()
$sampler = $null
try {
    $java = Join-Path $env:JAVA_HOME 'bin/java.exe'
    $jar = 'target/verity-0.1.0-SNAPSHOT.jar'
    $url = "http://127.0.0.1:$HttpPort"
    $run = ".local/$Project-durability"
    New-Item -ItemType Directory -Path "$run/docker" -Force | Out-Null
    Copy-Item -LiteralPath $jar -Destination "$run/verity.jar"
    $jar = "$run/verity.jar"
    if ($env:VERITY_JDBC_URL -notmatch '^jdbc:postgresql://127[.]0[.]0[.]1:[0-9]+/verity$') {
        throw 'A loopback VERITY_JDBC_URL pointing to the disposable verity database is required'
    }
    $dbPort = ([uri]($env:VERITY_JDBC_URL.Substring(5))).Port
    $wslRoot = (wsl -d $Distro -- pwd).Trim()
    function Invoke-DbCompose {
        wsl -d $Distro -- env "DOCKER_CONFIG=$wslRoot/$run/docker" docker compose -p $Project -f compose.yml -f $ComposeOverride @args
        if ($LASTEXITCODE) { throw "Compose failed for $Project" }
    }
    $ports = @(Invoke-DbCompose port db 5432)
    if ($ports -notcontains "127.0.0.1:$dbPort") { throw 'Unexpected disposable DB mapping' }
    & $java -jar $jar --spring.profiles.active=migrate *> "$run/migrate.log"
    if ($LASTEXITCODE) { throw 'Migration process failed' }
    $env:VERITY_ANALYST_PASSWORD = [guid]::NewGuid().ToString('N')
    $api = Start-Process $java -ArgumentList '-jar',$jar,"--server.port=$HttpPort" -WindowStyle Hidden -PassThru -RedirectStandardOutput "$run/api.log" -RedirectStandardError "$run/api-error.log"
    function Start-VerificationWorkers([string]$phase) {
        foreach ($index in 1..$WorkerCount) {
            $log = if ($phase) { "$run/worker-$index-$phase" } else { "$run/worker-$index" }
            Start-Process $java -ArgumentList '-jar',$jar,'--spring.profiles.active=worker',"--VERITY_WORKER_BATCH_SIZE=$WorkerBatch" -WindowStyle Hidden -PassThru -RedirectStandardOutput "$log.log" -RedirectStandardError "$log-error.log"
        }
    }
    $workers = @(Start-VerificationWorkers '')
    $healthy = $false
    for ($i=0; $i -lt 45; $i++) {
        try { $healthy = (Invoke-RestMethod "$url/actuator/health" -TimeoutSec 2).status -eq 'UP' } catch {}
        if ($healthy) { break }
        if ($api.HasExited) { throw 'API exited before becoming healthy' }
        Start-Sleep -Milliseconds 500
    }
    if (!$healthy) { throw 'API never became healthy' }
    python simulator/golden.py "$run/sources"
    if ($LASTEXITCODE) { throw 'Golden source generation failed' }
    python scripts/demo.py "$run/sources" --url $url | Tee-Object "$run/before.json"
    if ($LASTEXITCODE) { throw 'Golden result did not match before database restart' }
    foreach ($process in $workers) {
        if (!$process.HasExited) { Stop-Process -Id $process.Id }
        if (!$process.WaitForExit(10000)) { throw 'Worker failed to stop before the restart test' }
    }
    $key = [guid]::NewGuid().ToString()
    $analystAuth = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes("analyst:$env:VERITY_ANALYST_PASSWORD"))
    $headers = @{ Authorization = "Basic $analystAuth"; 'Idempotency-Key' = $key }
    $runUrl = "$url/api/v1/reconciliation/runs"
    $request = @{kind='payment'; reference='restart-empty'; asOf='2020-01-01T00:00:00Z'} | ConvertTo-Json
    $accepted = Invoke-RestMethod -Uri $runUrl -Method Post -Headers $headers -Body $request -ContentType 'application/json' -TimeoutSec 15
    if ($accepted.status -ne 'ACCEPTED' -or $accepted.runId -ne $key) { throw 'Run was not durably accepted before restart' }
    Invoke-DbCompose stop db
    python scripts/check-storage-outage.py "$run/sources" --url $url
    if ($LASTEXITCODE) { throw 'The API did not reject the receipt during the planned outage' }
    $unavailable = Invoke-WebRequest -Uri "$runUrl/$key" -Headers $headers -SkipHttpErrorCheck -TimeoutSec 15
    if ($unavailable.StatusCode -ne 503) { throw "Scoped run outage returned HTTP $($unavailable.StatusCode), expected 503" }
    Invoke-DbCompose up -d --wait db
    $persistent = $null
    for ($i=0; $i -lt 12; $i++) {
        $read = Invoke-WebRequest -Uri "$runUrl/$key" -Headers $headers -SkipHttpErrorCheck -TimeoutSec 15
        if ($read.StatusCode -eq 200) {
            $persistent = $read.Content | ConvertFrom-Json
            break
        }
        if ($read.StatusCode -ne 503) { throw "Unexpected scoped run response after restart: $($read.StatusCode)" }
        Start-Sleep -Milliseconds 500
    }
    if ($persistent.status -ne 'ACCEPTED' -or $persistent.acceptedAt -ne $accepted.acceptedAt) {
        throw 'Accepted run did not survive database restart'
    }
    $workers = @(Start-VerificationWorkers 'restarted')
    $completed = $null
    for ($i=0; $i -lt 45; $i++) {
        $completed = Invoke-RestMethod -Uri "$runUrl/$key" -Headers $headers -TimeoutSec 5
        if ($completed.status -eq 'COMPLETED') { break }
        if (@($workers | Where-Object { !$_.HasExited }).Count -eq 0) {
            throw 'All restarted workers exited before completing the accepted run'
        }
        Start-Sleep -Milliseconds 500
    }
    if ($completed.status -ne 'COMPLETED' -or $completed.summary.resultCount -ne 0) {
        throw 'Restarted workers failed to complete the preserved empty run'
    }
    $completed | ConvertTo-Json -Depth 8 | Set-Content "$run/restarted-run.json"
    'PASS: An accepted scoped run survived PostgreSQL restart and completed after workers restarted.'
    python scripts/demo.py "$run/sources" --url $url | Tee-Object "$run/after.json"
    if ($LASTEXITCODE) { throw 'Golden result did not match after database restart' }
    if ((Get-FileHash "$run/before.json").Hash -ne (Get-FileHash "$run/after.json").Hash) {
        throw 'Canonical demo result or receipt IDs changed after restart'
    }
    'PASS: PostgreSQL restarted with persistent receipt IDs and financial effects.'
    if ($SmokePayments -gt 0) {
        $inputPath = if ($InputDirectory) { (Resolve-Path -LiteralPath $InputDirectory).Path } else { "$run/workload" }
        if (!$InputDirectory) {
            python bench/generate.py $inputPath --payments $SmokePayments --seed $SmokeSeed
            if ($LASTEXITCODE) { throw 'Workload generation failed' }
        }
        $manifest = Get-Content "$inputPath/manifest.json" -Raw | ConvertFrom-Json
        if ($manifest.logical_payments -ne $SmokePayments -or $manifest.seed -ne $SmokeSeed) {
            throw 'Input manifest does not agree with the selected count and seed'
        }
        $databaseOptions = if ($DatabaseVerify) { @('--database-container', "$Project-db-1", '--distro', $Distro) } else { @() }
        if ($ProfileRun) {
            "CREATE EXTENSION IF NOT EXISTS pg_stat_statements; SELECT pg_stat_statements_reset();" |
                wsl -d $Distro -- docker exec -i "$Project-db-1" psql -XAt -v ON_ERROR_STOP=1 -U verity_bootstrap -d verity |
                Set-Content "$run/profile-setup.txt"
            if ($LASTEXITCODE) { throw 'Disposable PostgreSQL profiling setup failed' }
            $jcmd = Join-Path $env:JAVA_HOME 'bin/jcmd.exe'
            $pids = @($api.Id) + @($workers | ForEach-Object Id)
            foreach ($id in $pids) {
                & $jcmd $id JFR.start name=verity settings=profile *> "$run/jfr-$id-start.txt"
                if ($LASTEXITCODE) { throw "JFR could not start for benchmark process $id" }
            }
            $sampler = Start-Job -ArgumentList (Get-Location).Path,$Distro,"$Project-db-1",$run,($pids -join ',') -ScriptBlock {
                param($Root,$Distribution,$Container,$Output,$ProcessIds)
                Set-Location -LiteralPath $Root
                $ids = $ProcessIds -split ','
                while ($true) {
                    Get-Content verify/profile-snapshot.sql -Raw |
                        wsl -d $Distribution -- docker exec -i $Container psql -XAtq -U verity_bootstrap -d verity |
                        Add-Content "$Output/profile-postgres.ndjson"
                    [pscustomobject]@{at=[DateTimeOffset]::UtcNow.ToString('o'); processes=@(
                        Get-Process -Id $ids -ErrorAction SilentlyContinue | Select-Object Id,CPU,WorkingSet64,PeakWorkingSet64
                    )} | ConvertTo-Json -Compress -Depth 3 | Add-Content "$Output/profile-jvm.ndjson"
                    Start-Sleep -Seconds 8
                }
            }
        }
        $timeoutOptions = if ($null -ne $CompletionTimeoutSeconds) { @('--completion-timeout', $CompletionTimeoutSeconds) } else { @() }
        python bench/run.py $inputPath "$run/oracle" --url $url --clients $SmokeClients --http-batch $HttpBatch @databaseOptions @timeoutOptions
        $benchExit = $LASTEXITCODE
        if ($ProfileRun) {
            Stop-Job $sampler
            foreach ($id in $pids) {
                & $jcmd $id JFR.dump name=verity "filename=$run/jfr-$id.jfr" *> "$run/jfr-$id-dump.txt"
                if ($LASTEXITCODE) { throw "JFR could not dump benchmark process $id" }
            }
            Get-Content verify/profile-statements.sql -Raw |
                wsl -d $Distro -- docker exec -i "$Project-db-1" psql -Xq -U verity_bootstrap -d verity |
                Set-Content "$run/profile-statements.csv"
            if ($LASTEXITCODE) { throw 'PostgreSQL statement profile export failed' }
        }
        if ($benchExit) { throw 'Oracle workload failed' }
        $measurements = Get-Content verify/invariants.sql -Raw |
            wsl -d $Distro -- env "DOCKER_CONFIG=$wslRoot/$run/docker" docker compose -p $Project -f compose.yml -f $ComposeOverride exec -T db psql -X -A -t -q -U verity_bootstrap -d verity
        if ($LASTEXITCODE) { throw 'Database invariant query failed' }
        $measurements | Tee-Object "$run/oracle/sql-invariants.txt"
        if (@($measurements | Where-Object { $_ -match '\|0$' }).Count -ne 8) { throw 'Database invariants failed' }
        $timingJson = Get-Content verify/workload-metrics.sql -Raw |
            wsl -d $Distro -- env "DOCKER_CONFIG=$wslRoot/$run/docker" docker compose -p $Project -f compose.yml -f $ComposeOverride exec -T db psql -X -A -t -q -U verity_bootstrap -d verity -v "prefix=bench-${SmokeSeed}-"
        if ($LASTEXITCODE) { throw 'Payout times query failed' }
        $timingJson | Tee-Object "$run/oracle/durable-timings.json"
        $timing = $timingJson | ConvertFrom-Json
        if ($timing.payout_samples -ne [math]::Ceiling($SmokePayments / 5) -or $timing.negative_last_receipt_samples -ne 0) {
            throw 'Payout timing sample coverage is incomplete or ordered incorrectly'
        }
        Get-Content verify/workload-payments.sql -Raw |
            wsl -d $Distro -- env "DOCKER_CONFIG=$wslRoot/$run/docker" docker compose -p $Project -f compose.yml -f $ComposeOverride exec -T db psql -X -A -t -q -U verity_bootstrap -d verity -v "prefix=bench-${SmokeSeed}-" |
            Set-Content -Encoding utf8 "$run/oracle/payment-projection.ndjson"
        if ($LASTEXITCODE) { throw 'Payment projection export failed' }
        python verify/compare_payments.py $inputPath "$run/oracle/payment-projection.ndjson" |
            Tee-Object "$run/oracle/payment-verification.json"
        if ($LASTEXITCODE) { throw 'Payment projection verification failed' }
    }
} finally {
    if ($null -ne $sampler) {
        Stop-Job $sampler -ErrorAction SilentlyContinue
        Remove-Job $sampler -ErrorAction SilentlyContinue
    }
    foreach ($process in @($api) + $workers) {
        if ($null -ne $process -and !$process.HasExited) { Stop-Process -InputObject $process }
    }
    Pop-Location
}
