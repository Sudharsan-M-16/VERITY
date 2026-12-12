#Requires -Version 7.2
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$jar = Join-Path $root '.local/tla2tools-1.8.0.jar'
if ((Get-FileHash $jar).Hash -ne '05d7411488abe0abaa2a9f6c8cbb2a1cfa5003e25775b3b8e4c80999bb32f63e') {
    throw 'TLC tool checksum mismatch'
}
$java = Join-Path $env:JAVA_HOME 'bin/java.exe'
$work = Join-Path $root ('.local/models-' + [guid]::NewGuid().ToString('N').Substring(0,10))
New-Item -ItemType Directory -Path $work | Out-Null
"Evidence: $work"
$cases = @(
    @('ReceiptWorker','PartialCommit','PostedFromTerminalEvent'),
    @('ShortfallPosting','PartialShortfall','AtomicEffect'),
    @('PayoutReview','StalePayoutReview','ReviewWasCurrent'),
    @('MovementOwnership','DuplicateOwnership','Exclusive'),
    @('AllocationRelease','StaleActiveClaim','Exclusive'),
    @('CompensatingReversal','MissingReversalCredit','Balanced')
)
Push-Location $work
try {
    foreach ($case in $cases) {
        $model,$mutation,$invariant = $case
        Copy-Item -LiteralPath "$root/verify/formal/$model.tla" -Destination $work
        foreach ($config in $model,$mutation) {
            Copy-Item -LiteralPath "$root/verify/formal/$config.cfg" -Destination $work
            & $java -Xmx256m -XX:+UseParallelGC -cp $jar tlc2.TLC -workers 2 -metadir "states-$config" -config "$config.cfg" $model *> "$config.log"
            $code = $LASTEXITCODE
            $log = Get-Content "$config.log" -Raw
            if ($config -eq $model) {
                if ($code -ne 0 -or $log -notmatch 'Model checking completed. No error has been found') {
                    throw "Model failed. Inspect $config.log (exit $code)"
                }
            } elseif ($code -ne 12 -or $log -notmatch "Invariant $invariant is violated") {
                throw "Mutation failed to demonstrate $invariant. Inspect $config.log (exit $code)"
            }
            $summary = (Select-String -Path "$config.log" -Pattern 'states generated,').Line
            "PASS $config exit=$code $summary"
        }
    }
} finally {
    Pop-Location
}
