[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$InputDirectory,
    [ValidateRange(1024,65535)][int]$HttpPort = 58089,
    [ValidateRange(1,5)][int]$Repetitions = 2,
    [ValidateRange(1,16)][int]$Clients = 16,
    [string]$Distro = 'FedoraLinux-42'
)
$ErrorActionPreference = 'Stop'
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    $input = (Resolve-Path -LiteralPath $InputDirectory).Path
    $out = ".local/transaction-modes-$([guid]::NewGuid().ToString('N').Substring(0,10))"
    New-Item -ItemType Directory -Path $out | Out-Null
    "Evidence: $out"
    $modes = @(
        @{ name='single'; http=1; worker=1; isolation='read_committed' }
        @{ name='http-batch'; http=64; worker=1; isolation='read_committed' }
        @{ name='both-batches'; http=64; worker=8; isolation='read_committed' }
        @{ name='serializable'; http=64; worker=8; isolation='serializable' }
    )
    $trials = @()
    $expectedState = $null
    for ($repeat = 1; $repeat -le $Repetitions; $repeat++) {
        $indices = if ($repeat % 2) { 0..($modes.Count - 1) } else { ($modes.Count - 1)..0 }
        foreach ($i in $indices) {
            $mode = $modes[$i]
            $log = "$out/$repeat-$($mode.name).log"
            & "$PSScriptRoot/run-container-workload.ps1" -InputDirectory $input -Distro $Distro -HttpPort $HttpPort -HttpBatch $mode.http -WorkerBatch $mode.worker -Workers 2 -Clients $Clients -Isolation $mode.isolation *> $log
            $output = Get-Content $log -Raw
            if (!$output.Contains('PASS: workload matched')) { throw "Trial failed. See $log" }
            $experiment = [regex]::Match($output,'\.local/verity-check-[a-f0-9]{10}-workload').Value
            if (!$experiment) { throw "Trial evidence directory missing: $log" }
            $report = Get-Content "$experiment/oracle/report.json" -Raw | ConvertFrom-Json
            $timing = Get-Content "$experiment/oracle/durable-timings.json" -Raw | ConvertFrom-Json
            $identity = $report.manifest.event_sha256 + ':' + $report.manifest.label_sha256 + ':' + $report.canonical_sha256
            if ($expectedState -and $identity -ne $expectedState) { throw 'Trial inputs or canonical outcomes differ' }
            $expectedState = $identity
            $trials += [pscustomobject]@{repeat=$repeat; mode=$mode.name; evidence=$experiment; http_batch=$mode.http
                worker_batch=$mode.worker; isolation=$mode.isolation; clients=$Clients; events=$report.accepted
                event_sha256=$report.manifest.event_sha256; canonical_sha256=$report.canonical_sha256
                receipt_p95_ms=$report.receipt_latency.p95_ms; intake_events_s=$report.accepted_events_per_second
                durable_p95_ms=$timing.last_receipt_to_final_decision_ms[1]; verified_s=$report.total_verified_seconds}
            $trials | ConvertTo-Json -Depth 8 | Set-Content "$out/trials.json"
            "Passed trial $repeat, mode $($mode.name)"
        }
    }
    $trials | Format-Table mode,repeat,intake_events_s,receipt_p95_ms,durable_p95_ms,verified_s
} finally {
    Pop-Location
}
