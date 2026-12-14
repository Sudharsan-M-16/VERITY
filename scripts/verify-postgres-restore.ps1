[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [ValidatePattern('^verity-(check|console)-[0-9a-f]{10}-db-1$')][string]$Container,
    [ValidatePattern('^(verity|verity_it_[0-9a-f]{32})$')][string]$Database = 'verity',
    [string]$Distro = 'FedoraLinux-42',
    [switch]$OffCluster,
    [ValidatePattern('^sha256:[0-9a-f]{64}$')][string]$DatabaseImage,
    [ValidatePattern('^sha256:[0-9a-f]{64}$')][string]$ApplicationImage,
    [ValidatePattern('^[0-9.]+/[0-9]+$')][string]$NetworkSubnet,
    [ValidateRange(1024,65535)][int]$HttpPort = 58159,
    [ValidatePattern('^verity-v22-rollback:[0-9a-f]{7,40}$')][string]$RollbackImage
)
$ErrorActionPreference = 'Stop'
if ($OffCluster -and !$NetworkSubnet) { throw 'Supply an isolated subnet for the new cluster' }
if ($RollbackImage -and !$OffCluster) { throw 'Application rollback requires a separate restore cluster' }
if (($DatabaseImage -or $ApplicationImage) -and (!$OffCluster -or !$DatabaseImage -or !$ApplicationImage -or $RollbackImage)) {
    throw 'Pinned restore requires both image IDs, a separate cluster and no rollback tag'
}
function Invoke-Database {
    wsl -d $Distro -- docker exec $Container @args
    if ($LASTEXITCODE) { throw "PostgreSQL command failed for $Container" }
}
function Invoke-RestoreDatabase {
    wsl -d $Distro -- docker exec $restoreContainer @args
    if ($LASTEXITCODE) { throw "PostgreSQL command failed for $restoreContainer" }
}

$project = $Container.Substring(0, $Container.Length - '-db-1'.Length)
$labels = wsl -d $Distro -- docker inspect --format '{{index .Config.Labels "com.docker.compose.project"}} {{index .Config.Labels "com.docker.compose.service"}}' $Container
if ($LASTEXITCODE -or $labels.Trim() -ne "$project db") {
    throw 'Expected the database service from a named disposable verification project'
}
$events = Invoke-Database psql -XAtq -v ON_ERROR_STOP=1 -U verity_bootstrap -d $Database -c 'SELECT count(*) FROM source_events'
if ([long]$events -gt 4000) { throw 'Use a disposable smoke database with at most 4,000 source events' }
$copy = 'verity_restore_' + [guid]::NewGuid().ToString('N').Substring(0, 16)
$archive = "/tmp/$copy.dump"
$restoreContainer = $Container
$restoreDatabase = $copy
$restoreProject = 'verity-restore-' + [guid]::NewGuid().ToString('N').Substring(0,10)
$evidence = ".local/$restoreProject"
$composeFiles = @('-f','compose.yml','-f',"$evidence/network.yml")
$names = @('VERITY_BOOTSTRAP_PASSWORD','VERITY_MIGRATION_PASSWORD','VERITY_DB_PASSWORD',
           'VERITY_AUDIT_PASSWORD','VERITY_INGEST_PASSWORD','VERITY_HTTP_PORT','WSLENV')
$previous = @{}
foreach ($name in $names) { $previous[$name] = [Environment]::GetEnvironmentVariable($name,'Process') }
function Invoke-RestoreCompose {
    wsl -d $Distro -- docker compose @composeFiles -p $restoreProject @args
    if ($LASTEXITCODE) { throw "Compose failed for $restoreProject" }
}

Push-Location (Split-Path -Parent $PSScriptRoot)
try {
if ($OffCluster) {
    New-Item -ItemType Directory -Path $evidence | Out-Null
    foreach ($name in $names[0..4]) {
        [Environment]::SetEnvironmentVariable($name,[guid]::NewGuid().ToString('N'),'Process')
    }
    $env:VERITY_HTTP_PORT = "$HttpPort"
    $env:WSLENV = (@($previous.WSLENV) + $names[0..5] | Where-Object { $_ }) -join ':'
    @"
networks:
  default:
    ipam:
      config:
        - subnet: $NetworkSubnet
"@ | Set-Content -LiteralPath "$evidence/network.yml"
    if ($DatabaseImage) {
        foreach ($id in $DatabaseImage, $ApplicationImage) {
            $resolved = wsl -d $Distro -- docker image inspect --format '{{.Id}}' $id
            if ($LASTEXITCODE -or $resolved -cne $id) { throw 'Pinned restore image unavailable' }
        }
        Add-Content "$evidence/network.yml" "services:`n  db: {image: '$DatabaseImage', pull_policy: never}"
    }
    Invoke-RestoreCompose up -d --wait db *> "$evidence/compose.log"
    $restoreContainer = "$restoreProject-db-1"
    $restoreDatabase = 'verity'
    if ($DatabaseImage) {
        $running = wsl -d $Distro -- docker inspect --format '{{.Image}}' $restoreContainer
        if ($LASTEXITCODE -or $running -cne $DatabaseImage) { throw 'Wrong restore database image' }
    }
}
$timer = [Diagnostics.Stopwatch]::StartNew()
Invoke-Database pg_dump -U verity_bootstrap -d $Database --format=custom --file=$archive
$dumpSeconds = $timer.Elapsed.TotalSeconds
$archiveSha = (Invoke-Database sha256sum $archive).Split(' ')[0]
if ($OffCluster) {
    wsl -d $Distro -- docker cp "${Container}:$archive" "$evidence/restore.dump"
    if ($LASTEXITCODE) { throw 'Export from source container failed' }
    wsl -d $Distro -- docker cp "$evidence/restore.dump" "${restoreContainer}:$archive"
    if ($LASTEXITCODE) { throw 'Import to isolated container failed' }
    if ((Invoke-RestoreDatabase sha256sum $archive).Split(' ')[0] -ne $archiveSha) {
        throw 'Transferred archive checksum differs from the source'
    }
} else {
    Invoke-Database createdb -U verity_bootstrap -O verity_owner $copy
}
Invoke-RestoreDatabase pg_restore -U verity_bootstrap --exit-on-error --single-transaction --dbname=$restoreDatabase $archive
$restoreSeconds = $timer.Elapsed.TotalSeconds - $dumpSeconds

$relations = @(
    'source_events', 'audit_events', 'work_items', 'economic_facts', 'journals', 'journal_lines',
    'payment_decisions', 'payment_evidence', 'payment_case_proposals', 'payment_case_reviews',
    'payment_investigation_notes', 'payout_decisions', 'payout_evidence', 'payout_allocations',
    'payout_movement_ownership', 'payout_manual_movements', 'payout_recommendations',
    'payout_recommendation_approvals', 'payout_release_proposals', 'payout_allocation_releases',
    'payout_shortfall_adjustments', 'shortfall_reversal_approvals', 'reconciliation_runs',
    'reconciliation_run_attempts', 'reconciliation_run_outcomes', 'signed_ingest_nonces', 'signed_ingest_revocations'
)
# Include the rest of the schema and migration history. Keep the explicit required set above.
$inventory = "SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename COLLATE `"C`""
$tables = @(Invoke-Database psql -XAtq -v ON_ERROR_STOP=1 -U verity_bootstrap -d $Database -c $inventory)
$restoredTables = @(Invoke-RestoreDatabase psql -XAtq -v ON_ERROR_STOP=1 -U verity_bootstrap -d $restoreDatabase -c $inventory)
if (!$tables.Count -or ($tables -cnotmatch '^[a-z_][a-z_0-9]*$') -or
    ($tables -join ',') -cne ($restoredTables -join ',')) { throw 'Restore table inventory differs or contains unsupported names' }
foreach ($required in $relations) {
    if ($required -cnotin $tables) { throw "Missing required table $required" }
}
$checks = foreach ($relation in $tables) {
    $sql = @'
SELECT count(*) || ':' || encode(sha256(convert_to(coalesce(string_agg(row, chr(10) ORDER BY row COLLATE "C"),''),'UTF8')),'hex')
FROM (SELECT to_jsonb(t)::text AS row FROM public.{0} t) rows
'@ -f $relation
    $old = Invoke-Database psql -XAtq -v ON_ERROR_STOP=1 -U verity_bootstrap -d $Database -c $sql
    $new = Invoke-RestoreDatabase psql -XAtq -v ON_ERROR_STOP=1 -U verity_bootstrap -d $restoreDatabase -c $sql
    if ($old -cnotmatch '^[0-9]+:[0-9a-f]{64}$' -or $old -cne $new) { throw "Restored $relation differs from source" }
    $count, $sha = $old -split ':'
    [pscustomobject]@{ relation=$relation; rows=[long]$count; sha256=$sha }
}
$permissions = "SELECT has_table_privilege('verity_runtime','public.journals','UPDATE') || ':' || has_table_privilege('verity_runtime','public.journals','SELECT')"
if ((Invoke-RestoreDatabase psql -XAtq -v ON_ERROR_STOP=1 -U verity_bootstrap -d $restoreDatabase -c $permissions) -ne 'false:true') {
    throw 'Restored journal runtime permissions differ from the security policy'
}
$health = $null
if ($OffCluster) {
    $scope = "SELECT current_user || ':' || has_database_privilege(current_user,current_database(),'TEMP') || ':' || has_schema_privilege(current_user,'public','CREATE') || ':' || has_table_privilege(current_user,'public.source_events','DELETE')"
    $auth = $scope | wsl -d $Distro -- docker exec -i $restoreContainer sh -c 'export PGPASSWORD=$VERITY_DB_PASSWORD; exec psql -h 127.0.0.1 -XAtq -v ON_ERROR_STOP=1 -U verity_runtime -d verity'
    if ($LASTEXITCODE -or $auth -ne 'verity_runtime:false:false:false') {
        throw "Unexpected restored runtime role scope: $auth"
    }
    $counts = Get-Content verify/invariants.sql -Raw |
        wsl -d $Distro -- docker exec -i $restoreContainer psql -XAtq -v ON_ERROR_STOP=1 -U verity_bootstrap -d $restoreDatabase
    if ($LASTEXITCODE -or @($counts).Count -ne 8 -or @($counts | Where-Object { $_ -match '\|0$' }).Count -ne 8) {
        throw 'Restored cluster failed SQL invariants'
    }
    if ($RollbackImage -or $ApplicationImage) {
        $requested = if ($ApplicationImage) { $ApplicationImage } else { $RollbackImage }
        $imageId = wsl -d $Distro -- docker image inspect --format '{{.Id}}' $requested
        if ($LASTEXITCODE -or $imageId -notmatch '^sha256:[0-9a-f]{64}$') { throw 'Local rollback image is missing' }
        @"
services:
  api:
    image: "$imageId"
    pull_policy: never
  worker:
    image: "$imageId"
    pull_policy: never
"@ | Set-Content -LiteralPath "$evidence/rollback.yml"
        $composeFiles += @('-f', "$evidence/rollback.yml")
        Invoke-RestoreCompose up -d --no-build --no-deps api worker *>> "$evidence/compose.log"
        foreach ($service in 'api', 'worker') {
            $actual = wsl -d $Distro -- docker inspect --format '{{.Image}}' "$restoreProject-$service-1"
            if ($LASTEXITCODE -or $actual -ne $imageId) { throw "Incorrect rollback image for $service" }
        }
    } else {
        Invoke-RestoreCompose up -d --build api worker *>> "$evidence/compose.log"
    }
    $url = "http://127.0.0.1:$HttpPort"
    for ($i=0; $i -lt 45; $i++) {
        try { $health = (Invoke-RestMethod "$url/actuator/health" -TimeoutSec 2).status } catch {}
        if ($health -eq 'UP') { break }
        Start-Sleep -Seconds 1
    }
    if ($health -ne 'UP') { throw 'Application did not start on the restored cluster' }
    $known = Invoke-RestoreDatabase psql -XAtq -v ON_ERROR_STOP=1 -U verity_bootstrap -d $restoreDatabase -c "SELECT event_id FROM source_events WHERE tenant_id='demo-merchant-01' ORDER BY event_id LIMIT 1"
    if (!$known) { throw 'Restore fixture has no receipt for the demo auditor' }
    $basic = [Convert]::ToBase64String([Text.Encoding]::ASCII.GetBytes("auditor:$env:VERITY_AUDIT_PASSWORD"))
    $receipt = Invoke-RestMethod "$url/api/v1/events/$known" -Headers @{ Authorization = "Basic $basic" } -TimeoutSec 5
    if ($receipt.eventId -ne $known -or $receipt.processingStatus -ne 'DONE') {
        throw 'Restored application could not read the known completed receipt'
    }
}
[pscustomobject]@{
    source=$Container
    sourceDatabase=$Database
    restoredContainer=$restoreContainer
    restoredDatabase=$restoreDatabase
    offCluster=[bool]$OffCluster
    applicationHealth=$health
    rollbackImage=$RollbackImage
    applicationImage=$ApplicationImage
    databaseImage=$DatabaseImage
    sqlInvariants=$counts
    archive=$archive
    archiveSha256=$archiveSha
    dumpSeconds=[math]::Round($dumpSeconds, 3)
    restoreSeconds=[math]::Round($restoreSeconds, 3)
    verificationSeconds=[math]::Round($timer.Elapsed.TotalSeconds - $dumpSeconds - $restoreSeconds, 3)
    tables=@($checks)
} | ConvertTo-Json -Depth 6
} finally {
    if ($OffCluster -and (Test-Path -LiteralPath "$evidence/network.yml")) {
        try { Invoke-RestoreCompose stop *> "$evidence/stop.log" } catch { Write-Warning $_ }
    }
    foreach ($name in $names) { [Environment]::SetEnvironmentVariable($name,$previous[$name],'Process') }
    Pop-Location
}
