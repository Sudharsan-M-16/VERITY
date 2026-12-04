[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidatePattern('^verity-check-[0-9a-f]{10}$')][string]$Project,
    [Parameter(Mandatory)][string]$EvidenceDirectory,
    [ValidateRange(10,60)][int]$Seconds = 20,
    [string]$Distro = 'FedoraLinux-42'
)
$ErrorActionPreference = 'Stop'
$run = (Resolve-Path -LiteralPath $EvidenceDirectory).Path
$config = Get-Content "$run/configuration.json" -Raw | ConvertFrom-Json
if ($config.project -ne $Project -or !$config.profile_drain -or $config.workers -ne 2 -or
    @(Get-Content "$run/oracle/sql-invariants.txt" | Where-Object { $_ -match '\|0$' }).Count -ne 8) {
    throw 'Idle sampling requires a verified, disposable two-worker drain'
}
$db = "$Project-db-1"
$workers = @("$Project-worker-1", "$Project-worker-2")
$containers = @($db) + $workers
function Docker {
    wsl -d $Distro -- docker @args
    if ($LASTEXITCODE) { throw 'Docker command failed' }
}
function Query([string]$Sql) {
    $result = $Sql | wsl -d $Distro -- docker exec -i $db psql -XAtq -v ON_ERROR_STOP=1 -U verity_bootstrap -d verity
    if ($LASTEXITCODE) { throw 'PostgreSQL sample failed' }
    $result
}
$configured = Docker inspect --format '{{.State.Running}}' @containers
if ($configured -contains 'true') { throw 'Idle sampler requires stopped containers' }
try {
    Docker start $db | Out-Null
    $ready = $false
    for ($i=0; $i -lt 30; $i++) {
        wsl -d $Distro -- docker exec $db pg_isready -q -U verity_bootstrap -d verity
        if (!$LASTEXITCODE) { $ready = $true; break }
        Start-Sleep -Seconds 1
    }
    if (!$ready) { throw 'PostgreSQL did not become ready' }
    if ((Query "SELECT count(*) FROM work_items WHERE status<>'DONE'") -ne '0') { throw 'Idle queue is not empty' }
    $profileTimes = @(Get-Content "$run/drain-samples.ndjson" | ForEach-Object { ($_ | ConvertFrom-Json).at.ToUniversalTime().ToString('o') })
    $times = ($profileTimes | ForEach-Object { "'$_'::timestamptz" }) -join ','
    Query @"
WITH samples AS (SELECT unnest(ARRAY[$times]) AS sampled_at)
SELECT jsonb_agg(jsonb_build_object('at',s.sampled_at,'depth',q.depth,'oldest_age_seconds',q.age) ORDER BY s.sampled_at)
FROM samples s CROSS JOIN LATERAL (
    SELECT count(*) AS depth, extract(epoch FROM s.sampled_at-min(e.received_at)) AS age
    FROM source_events e JOIN work_items w USING (tenant_id,event_id)
    WHERE e.received_at<=s.sampled_at AND w.completed_at>s.sampled_at
) q;
"@ | Set-Content "$run/reconstructed-queue-age.json"
    Docker start @workers | Out-Null
    Start-Sleep -Seconds 12
    function Snapshot {
        $stats = Query @'
SELECT jsonb_build_object(
    'at',clock_timestamp(),
    'claims',coalesce((SELECT sum(calls) FROM pg_stat_statements
        WHERE dbid=(SELECT oid FROM pg_database WHERE datname=current_database())
          AND query LIKE '%FOR UPDATE OF w SKIP LOCKED%'),0),
    'commits',(SELECT xact_commit FROM pg_stat_database WHERE datname=current_database()),
    'wal_bytes',(SELECT wal_bytes FROM pg_stat_wal));
'@ | ConvertFrom-Json
        $usage = [ordered]@{}
        foreach ($name in $containers) {
            $cpu = Docker exec $name cat /sys/fs/cgroup/cpu.stat | Where-Object { $_ -match '^usage_usec ' }
            if (!$cpu) { throw 'No cumulative cgroup CPU counter' }
            $usage[$name] = [long]($cpu -split ' ')[1]
        }
        [pscustomobject]@{ postgres=$stats; cpu_usec=$usage }
    }
    $before = Snapshot
    Start-Sleep -Seconds $Seconds
    $after = Snapshot
    if ($after.postgres.claims -le $before.postgres.claims) { throw 'Workers made no idle claims' }
    [pscustomobject]@{ project=$Project; poll_ms=$config.worker_poll_ms; before=$before; after=$after } |
        ConvertTo-Json -Depth 6 | Set-Content "$run/idle-window.json"
} finally {
    Docker stop @workers $db | Out-Null
}
