#requires -Version 7.2
# Offline policy fixtures and signature rehearsal on a previously built local image.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidatePattern('^[0-9a-f]{7,40}$')][string]$Revision,
    [string]$Distribution = 'FedoraLinux-42'
)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
Push-Location (Split-Path $PSScriptRoot)
try {
    $commit = git rev-parse --verify "$Revision^{commit}"
    if ($LASTEXITCODE -ne 0 -or $commit -cnotmatch '^[0-9a-f]{40}$') {
        throw 'No unique local commit'
    }
    # Never test a changed policy or verifier against a historical build.
    git diff --quiet $commit -- .github/workflows/release.yml verify/check_release_policy.py verify/release_inventory.py scripts/check-local-provenance.sh
    if ($LASTEXITCODE -ne 0) { throw 'Release inputs differ from selected revision' }
    wsl.exe -d $Distribution -- python3 verify/check_release_policy.py
    if ($LASTEXITCODE -ne 0) { throw "Policy fixtures failed ($LASTEXITCODE)" }
    wsl.exe -d $Distribution -- sh scripts/check-local-provenance.sh $commit
    if ($LASTEXITCODE -ne 0) { throw "Inventory or signature check failed ($LASTEXITCODE)" }
    Write-Output "PASS local policy and inventory for $commit"
} finally {
    Pop-Location
}
