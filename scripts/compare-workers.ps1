[CmdletBinding()]
param(
    [string]$Distro = 'FedoraLinux-42',
    [ValidateRange(1024,65535)][int]$DbPort = 55437,
    [ValidateRange(1024,65535)][int]$HttpPort = 58085,
    [ValidateRange(1,8)][int]$Repetitions = 2,
    [ValidateRange(1,1000)][int]$Payments = 100,
    [ValidateRange(1,16)][int]$Clients = 4,
    [ValidateRange(0,2147483647)][int]$Seed = 54
)
$ErrorActionPreference = 'Stop'
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    $run = ".local/scaling-$([guid]::NewGuid().ToString('N').Substring(0,10))"
    New-Item -ItemType Directory $run | Out-Null
    $results = @()
    $artifacts = $null
    for ($repeat=1; $repeat -le $Repetitions; $repeat++) {
        $order = if ($repeat % 2) { @(1,2) } else { @(2,1) }
        foreach ($workers in $order) {
            $label = "trial-$repeat-workers-$workers"
            $log = "$run/$label.log"
            & "$PSScriptRoot/verify-local.ps1" -Distro $Distro -UsePackagedBuild -DbPort $DbPort -HttpPort $HttpPort -WorkerCount $workers -SmokePayments $Payments -SmokeSeed $Seed -SmokeClients $Clients *> $log
            $logText = Get-Content $log -Raw
            $project = [regex]::Match($logText,'verity-check-[a-f0-9]{10}').Value
            if (!$project) { throw "Cannot identify result files for $label" }
            $reports = ".local/$project-durability/oracle"
            $report = Get-Content "$reports/report.json" -Raw | ConvertFrom-Json
            $timing = Get-Content "$reports/durable-timings.json" -Raw | ConvertFrom-Json
            $payment = Get-Content "$reports/payment-verification.json" -Raw | ConvertFrom-Json
            $identity = $report.manifest.event_sha256 + ':' + $report.manifest.label_sha256 + ':' + $report.canonical_sha256
            if ($artifacts -and $artifacts -ne $identity) { throw 'Trial data or final state changed' }
            $artifacts = $identity
            $results += [pscustomobject]@{
                repetition=$repeat; workers=$workers; project=$project; accepted=$report.accepted;
                payments=$payment.verified_payment_projections; canonical_sha256=$report.canonical_sha256;
                accepted_events_per_second=$report.accepted_events_per_second; receipt_p95_ms=$report.receipt_latency.p95_ms;
                last_receipt_to_decision_p95_ms=$timing.last_receipt_to_final_decision_ms[1];
                ingest_seconds=$report.ingest_seconds; verified_terminal_seconds=$report.observed_terminal_seconds
            }
            $results | ConvertTo-Json -Depth 8 | Set-Content "$run/trials.json"
            "Completed $label"
        }
    }
    "Evidence: $run"
    $results | Format-Table workers,repetition,accepted_events_per_second,receipt_p95_ms,last_receipt_to_decision_p95_ms
} finally {
    Pop-Location
}
