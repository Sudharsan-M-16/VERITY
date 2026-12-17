[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$InputDirectory,
    [ValidatePattern('^[a-f0-9]{40}$')][string]$ReleaseRevision,
    [ValidatePattern('^sha256:[a-f0-9]{64}$')][string]$ReleaseImage,
    [ValidatePattern('^sha256:[a-f0-9]{64}$')][string]$DatabaseImage,
    [string]$Distro = 'FedoraLinux-42',
    [ValidatePattern('^[0-9.]+/[0-9]+$')][string]$NetworkSubnet,
    [ValidateRange(1024,65535)][int]$HttpPort = 58087,
    [switch]$ProfileDrain,
    [switch]$ProfileConcurrent,
    [switch]$WorkerLoss,
    [switch]$DatabaseOutage,
    [switch]$PoolPressure,
    [switch]$ProfileGates,
    [ValidateSet('','disabled','shared','tenant','combined')][string]$AdmissionMode = '',
    [ValidateRange(25,2000)][Nullable[int]]$EventsPerSecond,
    [ValidateRange(0,300)][int]$ReplayPercent = 0,
    [switch]$ProgressProbe,
    [switch]$RecoveryReplay,
    [ValidateRange(1,60)][int]$ProfileIntervalSeconds = 5,
    [ValidateRange(1,21600)][Nullable[int]]$CompletionTimeoutSeconds,
    [ValidateSet('joined','staged','keyed')][string]$ClaimLayout = 'joined',
    [switch]$RewriteBatchedInserts,
    [ValidateRange(1,64)][int]$HttpBatch = 64,
    [ValidateRange(1,32)][int]$WorkerBatch = 8,
    [ValidateRange(1,10000)][int]$WorkerPollMs = 100,
    [ValidateRange(1,8)][int]$Workers = 2,
    [ValidateRange(1,16)][int]$Clients = 8,
    [ValidateSet("read_committed","serializable")][string]$Isolation = "read_committed"
)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot/wsl-lifetime.ps1"
$lifetime = $null
Push-Location (Split-Path -Parent $PSScriptRoot)
$sampler = $null
$gate = $null
try {
    if ($ReleaseRevision -or $ReleaseImage -or $DatabaseImage) {
        if (!$ReleaseRevision -or !$ReleaseImage -or !$DatabaseImage -or $ProfileDrain) {
            throw 'Pinned concurrent runs require release revision, application ID and database ID, without drain profiling'
        }
    }
    $lifetime = Start-VerityWslLifetime $Distro
    if ($ProfileDrain -and $ProfileConcurrent) { throw 'Choose one profiling mode' }
    $collectProfile = $ProfileDrain -or $ProfileConcurrent
    $inputPath = (Resolve-Path -LiteralPath $InputDirectory).Path
    $manifest = Get-Content "$inputPath/manifest.json" -Raw | ConvertFrom-Json
    $multiTenant = $null -ne $manifest.tenant_topology
    if ($ReplayPercent -and !$EventsPerSecond) { throw 'Replay requires -EventsPerSecond' }
    if ($EventsPerSecond -and (!$multiTenant -or !$ProfileConcurrent -or $manifest.logical_payments -notin 1000,10000)) {
        throw 'Rate control requires a concurrent two-tenant 1k or 10k profile'
    }
    if ($multiTenant -and $manifest.logical_payments -eq 10000 -and
        (!$EventsPerSecond -or $EventsPerSecond -gt 300 -or $DatabaseOutage -or $WorkerLoss -or $ReplayPercent -or
         $manifest.tenant_topology -ne 'dominant')) {
        throw '10k pilot requires dominant paced control traffic at up to 300 events/s'
    }
    if ($PoolPressure -and ($DatabaseOutage -or $Clients -ne 16 -or $manifest.logical_payments -ne 1000)) {
        throw 'Pool pressure requires an isolated sixteen-client 1k trial'
    }
    if (($DatabaseOutage -or $PoolPressure) -and (!$EventsPerSecond -or $WorkerLoss -or $HttpBatch -ne 1 -or $ReplayPercent)) {
        throw 'Database outage requires paced single-event requests without other faults or duplicates'
    }
    if ($ProgressProbe -and $multiTenant) { throw 'Probe experiment requires single-tenant workload' }
    if ($WorkerLoss -and (!$multiTenant -or !$ProfileConcurrent -or $Workers -lt 2)) {
        throw 'Worker loss requires a concurrent two-tenant profile with at least two workers'
    }
    if ($multiTenant -and ($ProfileDrain -or $RecoveryReplay -or $Clients -lt 2)) {
        throw 'Two-tenant workload requires at least two HTTP clients and concurrent admission'
    }
    if ($ProfileGates -and !$AdmissionMode) {
        throw 'Nested gate measurements are for the admission comparison only'
    }
    if ($AdmissionMode -and (!$multiTenant -or $manifest.logical_payments -gt 1000 -or
        !$ProfileConcurrent -or $HttpBatch -ne 1 -or $DatabaseOutage -or $WorkerLoss -or $PoolPressure -or $ReplayPercent)) {
        throw 'Admission comparison requires a bounded two-tenant concurrent single-event workload without other faults'
    }
    $project = 'verity-check-' + [guid]::NewGuid().ToString('N').Substring(0,10)
    $run = ".local/$project-workload"
    New-Item -ItemType Directory -Path "$run/docker" | Out-Null
    $passwords = @('VERITY_BOOTSTRAP_PASSWORD','VERITY_MIGRATION_PASSWORD','VERITY_DB_PASSWORD',
                   'VERITY_INGEST_PASSWORD','VERITY_AUDIT_PASSWORD')
    if ($multiTenant) { $passwords += 'VERITY_SECOND_INGEST_PASSWORD' }
    if ($AdmissionMode) { $passwords += @('VERITY_ANALYST_PASSWORD','VERITY_REVIEWER_PASSWORD') }
    foreach ($name in $passwords) {
        [Environment]::SetEnvironmentVariable($name,[guid]::NewGuid().ToString('N'),'Process')
    }
    if ($AdmissionMode) {
        $scopes = foreach($tenant in 'demo-merchant-01','demo-merchant-02') {
            foreach($source in 'MERCHANT','PROCESSOR','BANK') {
                $material = [Convert]::ToBase64String([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))
                "bench-$tenant-$($source.ToLowerInvariant()):$($tenant):$($source):$material"
            }
        }
        $env:VERITY_SIGNING_KEYS = $scopes -join ';'
    }
    $env:VERITY_HTTP_PORT = $HttpPort
    $env:VERITY_WORKER_BATCH_SIZE = $WorkerBatch
    $env:VERITY_WORKER_POLL_MS = $WorkerPollMs
    $env:VERITY_WORKER_ISOLATION = $Isolation
    $env:VERITY_WORKER_CLAIM_LAYOUT = $ClaimLayout
    $env:VERITY_WORKER_REWRITE_BATCHED_INSERTS = $RewriteBatchedInserts.IsPresent.ToString().ToLowerInvariant()
    $variables = ($passwords + @('VERITY_SIGNING_KEYS','VERITY_HTTP_PORT','VERITY_WORKER_BATCH_SIZE','VERITY_WORKER_POLL_MS',
                                  'VERITY_WORKER_ISOLATION','VERITY_WORKER_CLAIM_LAYOUT',
                                  'VERITY_WORKER_REWRITE_BATCHED_INSERTS')) -join ':'
    $env:WSLENV = if ($env:WSLENV) { "$($env:WSLENV):$variables" } else { $variables }
    $composeFiles = @('-f','compose.yml')
    if ($ReleaseRevision) {
        $info = (wsl -d $Distro -- docker image inspect $ReleaseImage | ConvertFrom-Json)[0]
        if ($LASTEXITCODE -or $info.Id -cne $ReleaseImage -or
                $info.Config.Labels.'org.opencontainers.image.revision' -cne $ReleaseRevision) { throw 'Workload release label mismatch' }
        $dbId = wsl -d $Distro -- docker image inspect --format '{{.Id}}' $DatabaseImage
        if ($LASTEXITCODE -or $dbId -cne $DatabaseImage) { throw 'Workload database image mismatch' }
        'services:' | Set-Content "$run/release.yml"
        foreach ($service in @('db','migrate','api','worker')) {
            $id = if ($service -eq 'db') { $DatabaseImage } else { $ReleaseImage }
            "  ${service}: {image: '$id', pull_policy: never}" | Add-Content "$run/release.yml"
        }
        $composeFiles += @('-f',"$run/release.yml")
    }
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
    if ($collectProfile) {
        # Nested SQL separates the gate-row SELECT from work-item insertion.
        # Track it only in the backlog experiment, never on a deployed database.
        $nested = if ($ProfileGates) { ', "-c", "pg_stat_statements.track=all"' } else { '' }
        @"
services:
  db:
    command: ["postgres", "-c", "shared_preload_libraries=pg_stat_statements", "-c", "track_io_timing=on", "-c", "track_wal_io_timing=on"$nested]
"@ | Set-Content "$run/profile.yml"
        $composeFiles += @('-f',"$run/profile.yml")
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
    $revision = (git rev-parse HEAD).Trim()
    $dirty = [bool](git status --porcelain)
    [pscustomobject]@{ project=$project; input=$manifest; http_batch=$HttpBatch; worker_batch=$WorkerBatch
        workers=$Workers; clients=$Clients; worker_isolation=$Isolation; claim_layout=$ClaimLayout; worker_poll_ms=$WorkerPollMs
        rewrite_batched_inserts=[bool]$RewriteBatchedInserts; recovery_replay=[bool]$RecoveryReplay
        profile_drain=[bool]$ProfileDrain; profile_concurrent=[bool]$ProfileConcurrent; worker_loss=[bool]$WorkerLoss; database_outage=[bool]$DatabaseOutage; pool_pressure=[bool]$PoolPressure
        profile_interval_seconds=$ProfileIntervalSeconds; completion_timeout_seconds=$CompletionTimeoutSeconds
        events_per_second=$EventsPerSecond; admission_mode=$AdmissionMode; profile_gates=[bool]$ProfileGates
        replay_percent=$ReplayPercent
        progress_probe=[bool]$ProgressProbe
        subnet=$NetworkSubnet; distro=$Distro; api_port=$HttpPort
        source_revision=$revision; worktree_dirty=$dirty } |
        ConvertTo-Json -Depth 8 | Set-Content "$run/configuration.json"
    "Evidence: $run"
    $url = "http://127.0.0.1:$HttpPort"
    try {
        if ($ReleaseRevision) {
            Invoke-WorkloadCompose up -d --no-build --pull never --wait --scale "worker=$Workers" *> "$run/compose.log"
            $services = @('db','migrate','api') + @(1..$Workers | ForEach-Object { "worker-$_" })
            foreach ($service in $services) {
                $suffix = if ($service.StartsWith('worker-')) { $service } else { "$service-1" }
                $expected = if ($service -eq 'db') { $DatabaseImage } else { $ReleaseImage }
                $actual = wsl -d $Distro -- docker inspect --format '{{.Image}}' "$project-$suffix"
                if ($LASTEXITCODE -or $actual -cne $expected) { throw "Workload image mismatch for $service" }
                "$suffix|$actual" | Add-Content "$run/release-images.txt"
            }
            $ReleaseRevision | Set-Content "$run/release-revision.txt"
        } elseif ($ProfileDrain) {
            Invoke-WorkloadCompose build worker *> "$run/compose.log"
            Invoke-WorkloadCompose up -d --build --wait api *>> "$run/compose.log"
        } else {
            Invoke-WorkloadCompose up -d --build --wait --scale "worker=$Workers" *> "$run/compose.log"
        }
        $ready = $false
        for ($i=0; $i -lt 45; $i++) {
            try { $ready = (Invoke-RestMethod "$url/actuator/health" -TimeoutSec 2).status -eq 'UP' } catch {}
            if ($ready) { break }
            Start-Sleep -Seconds 1
        }
        if (!$ready) { throw "Workload API is unavailable. See $run/compose.log" }
        $admissionArgs = @()
        if ($EventsPerSecond) { $admissionArgs += @('--events-per-second',"$EventsPerSecond") }
        if ($ReplayPercent) { $admissionArgs += @('--replay-percent',"$ReplayPercent") }
        if ($ProgressProbe) { $admissionArgs += '--progress-probe' }
        if ($DatabaseOutage -or $PoolPressure) { $admissionArgs += '--database-outage' }
        if ($RecoveryReplay) { $admissionArgs += '--resume' }
        if ($CompletionTimeoutSeconds) { $admissionArgs += @('--completion-timeout',"$CompletionTimeoutSeconds") }
        if (!$ProfileDrain) {
            python simulator/golden.py "$run/sources"
            if ($LASTEXITCODE) { throw 'Golden source generation failed' }
            python scripts/demo.py "$run/sources" --url $url | Tee-Object "$run/golden.json"
            if ($LASTEXITCODE) { throw 'Golden verification failed' }
        }
        if ($AdmissionMode) {
            $limits = "BEGIN; SELECT configure_queue_limit(NULL,0,0); " +
                "SELECT configure_queue_limit(tenant_id,0,0) FROM tenants;"
            if ($AdmissionMode -in 'shared','combined') {
                $limits += "SELECT configure_queue_limit(NULL,256,128);"
            }
            if ($AdmissionMode -in 'tenant','combined') {
                $limits += "SELECT configure_queue_limit(tenant_id,64,32) FROM tenants;"
            }
            $limits += "COMMIT; SELECT coalesce(tenant_id,'GLOBAL'),stop_at,resume_at FROM queue_admission_limits ORDER BY tenant_id NULLS FIRST;"
            $limits | wsl -d $Distro -- docker exec -i "$project-db-1" psql -XAtq -v ON_ERROR_STOP=1 -U verity_bootstrap -d verity |
                Set-Content "$run/admission-policy.txt"
            if ($LASTEXITCODE) { throw 'Admission configuration failed' }
            $admissionArgs += '--queue-pressure'
        }
        if ($collectProfile) {
            if ($ProfileDrain) {
                $admissionArgs += @('--admission-marker',"$run/admission-complete")
            } else {
                'CREATE EXTENSION IF NOT EXISTS pg_stat_statements; SELECT pg_stat_statements_reset();' |
                    wsl -d $Distro -- docker exec -i "$project-db-1" psql -XAtq -v ON_ERROR_STOP=1 -U verity_bootstrap -d verity |
                    Set-Content "$run/profile-setup.txt"
                if ($LASTEXITCODE) { throw 'Could not initialize concurrent profile' }
                Export-WorkloadSql 'verify/drain-counters.sql' | Set-Content "$run/drain-before.json"
            }
            $gate = Start-Job -ArgumentList (Get-Location).Path,$Distro,$project,$run,$Workers,$wslRoot,($composeFiles -join '|'),([bool]$ProfileDrain),$ProfileIntervalSeconds,([bool]$WorkerLoss),([bool]$DatabaseOutage),([bool]$PoolPressure) -ScriptBlock {
                param($Root,$Dist,$ProjectName,$Output,$WorkerTotal,$LinuxRoot,$FileList,$WaitForAdmission,$Interval,$InjectLoss,$Outage,$Pressure)
                $ErrorActionPreference='Stop'
                Set-Location -LiteralPath $Root
                $files = $FileList -split '\|'
                $container = "$ProjectName-db-1"
                function Sql {
                    $input | wsl -d $Dist -- docker exec -i $container psql -XAtq -v ON_ERROR_STOP=1 -U verity_bootstrap -d verity
                    if ($LASTEXITCODE) { throw 'Profile database command failed' }
                }
                if ($WaitForAdmission) {
                    while (!(Test-Path "$Output/admission-complete")) { Start-Sleep -Milliseconds 250 }
                    'CREATE EXTENSION IF NOT EXISTS pg_stat_statements; SELECT pg_stat_statements_reset();' | Sql |
                        Set-Content "$Output/profile-setup.txt"
                    Get-Content verify/drain-counters.sql -Raw | Sql | Set-Content "$Output/drain-before.json"
                    Get-Content verify/profile-snapshot.sql -Raw | Sql | Add-Content "$Output/drain-samples.ndjson"
                    wsl -d $Dist -- env "DOCKER_CONFIG=$LinuxRoot/$Output/docker" docker compose @files -p $ProjectName up -d --no-deps --scale "worker=$WorkerTotal" worker *> "$Output/worker-start.log"
                    if ($LASTEXITCODE) { throw 'Profile workers could not start' }
                    New-Item -ItemType File -Path "$Output/workers-started" | Out-Null
                }
                while ($true) {
                    $sample = Get-Content verify/profile-snapshot.sql -Raw | Sql
                    $sample | Add-Content "$Output/drain-samples.ndjson"
                    if (($Outage -or $Pressure) -and ($sample | ConvertFrom-Json).queue.DONE -gt 300) {
                        if ($ProjectName -notmatch '^verity-check-[a-f0-9]{10}$') { throw 'Unknown fixture' }
                        $info = (wsl -d $Dist -- docker inspect $container | ConvertFrom-Json)[0]
                        if ($LASTEXITCODE -or !$info.State.Running -or
                            $info.Config.Labels.'com.docker.compose.project' -ne $ProjectName -or
                            $info.Config.Labels.'com.docker.compose.service' -ne 'db') {
                            throw 'Refusing to interrupt an unverified database'
                        }
                        if ($Pressure) {
                            # Bounded write barrier in the disposable fixture. Ordinary reads stay available.
                            $blocked = "BEGIN; SET LOCAL lock_timeout='2s'; SET LOCAL statement_timeout='6s'; LOCK TABLE source_events IN SHARE MODE; SELECT pg_sleep(3); SELECT count(*) FROM pg_locks WHERE relation='source_events'::regclass AND mode='RowExclusiveLock' AND NOT granted; SELECT pg_sleep(3); ROLLBACK;" | Sql
                            $waiting = @($blocked | Where-Object { $_ -match '^[0-9]+$' })
                            if ($waiting.Count -ne 1 -or $waiting[0] -ne '6') { throw 'API pool saturation not observed' }
                            @{victim=$container; blocked=[int]$waiting[0]; pool=6; timeout_ms=3000; before=($sample | ConvertFrom-Json).queue} |
                                ConvertTo-Json | Set-Content "$Output/pool-pressure.json"
                            $Pressure = $false
                            continue
                        }
                        $timer = [Diagnostics.Stopwatch]::StartNew()
                        try {
                            wsl -d $Dist -- docker stop -t 20 $info.Id | Out-Null
                            if ($LASTEXITCODE) { throw 'Database stop failed' }
                            $state = wsl -d $Dist -- docker inspect -f '{{.State.Status}}:{{.State.ExitCode}}' $info.Id
                            if ($LASTEXITCODE -or $state -ne 'exited:0') { throw 'Expected clean database stop' }
                            $stopped = $timer.Elapsed.TotalSeconds
                            Start-Sleep -Seconds 7
                        } finally {
                            wsl -d $Dist -- docker start $info.Id | Out-Null
                            if ($LASTEXITCODE) { throw 'Database restart failed' }
                        }
                        do {
                            Start-Sleep -Milliseconds 500
                            wsl -d $Dist -- docker exec $info.Id pg_isready -U verity_bootstrap -d verity *> $null
                            $healthy = $LASTEXITCODE -eq 0
                        } until ($healthy -or $timer.Elapsed.TotalSeconds -gt 60)
                        if (!$healthy) { throw 'Database readiness timed out' }
                        [pscustomobject]@{victim=$container; state=$state; stopped_s=$stopped
                            ready_s=$timer.Elapsed.TotalSeconds; before=($sample | ConvertFrom-Json).queue} |
                            ConvertTo-Json | Set-Content "$Output/database-outage.json"
                        $Outage = $false
                    }
                    if ($InjectLoss) {
                        $snapshot = $sample | ConvertFrom-Json
                        if ($snapshot.queue.READY -ge 100 -and $snapshot.queue.DONE -gt 5) {
                            if ($ProjectName -notmatch '^verity-check-[a-f0-9]{10}$') { throw 'Unknown fixture' }
                            $victim = "$ProjectName-worker-2"
                            $info = (wsl -d $Dist -- docker inspect $victim | ConvertFrom-Json)[0]
                            if ($LASTEXITCODE -or !$info.State.Running -or
                                $info.Config.Labels.'com.docker.compose.project' -ne $ProjectName -or
                                $info.Config.Labels.'com.docker.compose.service' -ne 'worker') {
                                throw 'Refusing to interrupt an unverified container'
                            }
                            wsl -d $Dist -- docker kill --signal=KILL $info.Id | Out-Null
                            if ($LASTEXITCODE) { throw 'Could not interrupt fixture worker' }
                            $state = wsl -d $Dist -- docker inspect -f '{{.State.Status}}:{{.State.ExitCode}}:{{.State.OOMKilled}}' $info.Id
                            if ($LASTEXITCODE -or $state -ne 'exited:137:false') { throw 'Worker loss unconfirmed' }
                            [pscustomobject]@{sample_at=$snapshot.at; ready=$snapshot.queue.READY; done=$snapshot.queue.DONE
                                victim=$victim; state=$state; confirmed_at=[DateTimeOffset]::UtcNow.ToString('o')} |
                                ConvertTo-Json | Set-Content "$Output/worker-loss.json"
                            $InjectLoss = $false
                        }
                    }
                    Start-Sleep -Seconds $Interval
                }
            }
        }
        $sampler = Start-Job -ArgumentList (Get-Location).Path,$Distro,$project,$run,$Workers,([bool]$ProfileDrain) -ScriptBlock {
            param($Root,$Distribution,$ProjectName,$Output,$WorkerTotal,$WorkersStartAfterAdmission)
            Set-Location -LiteralPath $Root
            $always = @("$ProjectName-db-1","$ProjectName-api-1")
            $workers = @(1..$WorkerTotal | ForEach-Object { "$ProjectName-worker-$_" })
            while ($true) {
                [DateTimeOffset]::UtcNow.ToString('o') | Add-Content "$Output/container-samples.log"
                $containers = if (!$WorkersStartAfterAdmission -or (Test-Path "$Output/workers-started")) {
                    $always + $workers
                } else { $always }
                wsl -d $Distribution -- docker stats --no-stream @containers | Add-Content "$Output/container-samples.log"
                Start-Sleep -Seconds 25
            }
        }
        if ($multiTenant) {
            python bench/multitenant.py $inputPath "$run/oracle" --url $url --clients $Clients --http-batch $HttpBatch --database-container "$project-db-1" --distro $Distro @admissionArgs
        } else {
            python bench/run.py $inputPath "$run/oracle" --url $url --clients $Clients --http-batch $HttpBatch --database-container "$project-db-1" --distro $Distro @admissionArgs
        }
        if ($LASTEXITCODE) {
            if ($gate) { Receive-Job $gate -Keep -ErrorAction Continue }
            throw 'Workload oracle verification failed'
        }
        if ($collectProfile) {
            if ($gate.State -eq 'Failed') { Receive-Job $gate -Keep -ErrorAction Stop }
            Stop-Job $gate
            if ($PoolPressure -and !(Test-Path "$run/pool-pressure.json")) { throw "Missing pressure sample" }
            if ($DatabaseOutage -and !(Test-Path "$run/database-outage.json")) { throw 'Missing database interruption' }
            if ($WorkerLoss -and !(Test-Path "$run/worker-loss.json")) { throw 'Required interruption did not occur' }
            if (!(Test-Path "$run/drain-before.json") -or !(Test-Path "$run/drain-samples.ndjson")) {
                throw 'Drain profile did not produce the initial counters and samples'
            }
            Export-WorkloadSql 'verify/drain-counters.sql' | Set-Content "$run/drain-after.json"
            Get-Content verify/profile-statements.sql -Raw |
                wsl -d $Distro -- docker exec -i "$project-db-1" psql -Xq -U verity_bootstrap -d verity |
                Set-Content "$run/drain-statements.csv"
            if ($LASTEXITCODE) { throw 'Statement statistics export failed' }
        }
        $images = (wsl -d $Distro -- docker inspect --format '{{.Name}} {{.Image}}' "$project-db-1" "$project-api-1" "$project-worker-1")
        if ($LASTEXITCODE) { throw 'Container image metadata export failed' }
        $images | Set-Content "$run/images.txt"
        if ($lifetime.HasExited) { throw 'WSL lifetime ended during workload' }
        if (!$multiTenant) {
            Export-WorkloadSql 'verify/drain-completions.sql' | Tee-Object "$run/drain-completions.json"
        }
        $counts = @(Export-WorkloadSql 'verify/invariants.sql')
        $counts | Tee-Object "$run/oracle/sql-invariants.txt"
        if ($counts.Count -ne 8 -or @($counts | Where-Object { $_ -match '\|0$' }).Count -ne 8) {
            throw 'One or more SQL invariants failed'
        }
        if ($multiTenant) {
            "PASS: workload matched the per-tenant oracles and SQL invariants. Evidence: $run"
            return
        }
        $timing = Export-WorkloadSql 'verify/workload-metrics.sql'
        $timing | Tee-Object "$run/oracle/durable-timings.json"
        $stats = $timing | ConvertFrom-Json
        if ($stats.payout_samples -ne $manifest.payout_count -or $stats.negative_last_receipt_samples -ne 0) {
            throw 'Incomplete durable timing samples'
        }
        Get-Content -LiteralPath 'verify/workload-payments.sql' -Raw |
            wsl -d $Distro -- docker exec -i "$project-db-1" psql -XAtq -U verity_bootstrap -d verity -v "prefix=bench-$($manifest.seed)-" |
            Set-Content -Encoding utf8 "$run/oracle/payment-projection.ndjson"
        if ($LASTEXITCODE) { throw 'Payment projection export failed' }
        python verify/compare_payments.py $inputPath "$run/oracle/payment-projection.ndjson" |
            Tee-Object "$run/oracle/payment-verification.json"
        if ($LASTEXITCODE) { throw 'Exact payment oracle verification failed' }
        "PASS: workload matched the oracle and SQL invariants. Evidence: $run"
    } finally {
        if ($null -ne $gate) {
            Stop-Job $gate -ErrorAction SilentlyContinue
            Remove-Job $gate -ErrorAction SilentlyContinue
        }
        if ($null -ne $sampler) {
            Stop-Job $sampler -ErrorAction SilentlyContinue
            Remove-Job $sampler -ErrorAction SilentlyContinue
        }
        Invoke-WorkloadCompose stop *> "$run/stop.log"
    }
} finally {
    Pop-Location
    Stop-VerityWslLifetime $lifetime
}
