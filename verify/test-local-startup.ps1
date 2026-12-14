#requires -Version 7.0
# Offline process fixture. No Docker engine or PostgreSQL installation is used.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$fixture = Join-Path $root ('.local/startup-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory "$fixture/scripts" | Out-Null
Copy-Item "$root/scripts/verify-local.ps1" "$fixture/scripts/"
@'
function Start-VerityWslLifetime { }
function Stop-VerityWslLifetime { }
function wsl {
    $script:LASTEXITCODE = 0
    if ($args[-1] -eq 'pwd') { return '/fixture' }
    $calls.Add($args -join ' ')
    if ($args -contains 'up') { $script:LASTEXITCODE = 19 }
    if ($args -contains 'stop' -and $failStop) { throw 'simulated stop failure' }
}
'@ | Set-Content "$fixture/scripts/wsl-lifetime.ps1"
foreach ($case in 'startup', 'keep', 'stop-failure') {
    $calls = [Collections.Generic.List[string]]::new()
    $failStop = $case -eq 'stop-failure'
    $keep = $case -eq 'keep'
    try {
        & "$fixture/scripts/verify-local.ps1" -KeepRunning:$keep -WarningAction SilentlyContinue
        throw 'The simulated startup error was lost'
    } catch {
        if ($_.Exception.Message -notmatch '^Compose operation failed for (verity-check-[0-9a-f]{10})$') { throw }
        $project = $Matches[1]
    }
    if ($calls[0] -notlike "* -p $project * up -d --wait db") { throw "Unexpected start in $case" }
    if ($keep) {
        if ($calls.Count -ne 1) { throw 'KeepRunning did not preserve the project' }
    } elseif ($calls.Count -ne 2 -or $calls[1] -notlike "* -p $project * stop db") {
        throw "Expected one project-scoped stop in $case"
    }
    "PASS $case"
}
