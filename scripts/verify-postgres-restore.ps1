[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [ValidatePattern('^verity-check-[0-9a-f]{10}-db-1$')][string]$Container,
    [ValidatePattern('^(verity|verity_it_[0-9a-f]{32})$')][string]$Database = 'verity',
    [string]$Distro = 'FedoraLinux-42'
)
$ErrorActionPreference = 'Stop'
function Invoke-Database {
    wsl -d $Distro -- docker exec $Container @args
    if ($LASTEXITCODE) { throw "PostgreSQL command failed for $Container" }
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
$timer = [Diagnostics.Stopwatch]::StartNew()
Invoke-Database pg_dump -U verity_bootstrap -d $Database --format=custom --file=$archive
$dumpSeconds = $timer.Elapsed.TotalSeconds
Invoke-Database createdb -U verity_bootstrap -O verity_owner $copy
Invoke-Database pg_restore -U verity_bootstrap --exit-on-error --single-transaction --dbname=$copy $archive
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
$checks = foreach ($relation in $relations) {
    $sql = @'
SELECT count(*) || ':' || encode(sha256(convert_to(coalesce(string_agg(row, chr(10) ORDER BY row COLLATE "C"),''),'UTF8')),'hex')
FROM (SELECT to_jsonb(t)::text AS row FROM public.{0} t) rows
'@ -f $relation
    $old = Invoke-Database psql -XAtq -v ON_ERROR_STOP=1 -U verity_bootstrap -d $Database -c $sql
    $new = Invoke-Database psql -XAtq -v ON_ERROR_STOP=1 -U verity_bootstrap -d $copy -c $sql
    if ($old -ne $new) { throw "Restored $relation differs from source" }
    $count, $sha = $old -split ':'
    [pscustomobject]@{ relation=$relation; rows=[long]$count; sha256=$sha }
}
$permissions = "SELECT has_table_privilege('verity_runtime','public.journals','UPDATE') || ':' || has_table_privilege('verity_runtime','public.journals','SELECT')"
if ((Invoke-Database psql -XAtq -v ON_ERROR_STOP=1 -U verity_bootstrap -d $copy -c $permissions) -ne 'false:true') {
    throw 'Restored journal runtime permissions differ from the security policy'
}
[pscustomobject]@{
    source=$Container
    sourceDatabase=$Database
    restoredDatabase=$copy
    archive=$archive
    archiveSha256=(Invoke-Database sha256sum $archive).Split(' ')[0]
    dumpSeconds=[math]::Round($dumpSeconds, 3)
    restoreSeconds=[math]::Round($restoreSeconds, 3)
    verificationSeconds=[math]::Round($timer.Elapsed.TotalSeconds - $dumpSeconds - $restoreSeconds, 3)
    tables=@($checks)
} | ConvertTo-Json -Depth 6
