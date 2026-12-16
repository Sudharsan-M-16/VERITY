#Requires -Version 5.1
# Operate a single Fedora WSL site. No global certificate or browser changes.
[CmdletBinding()]
param(
    [Parameter(Mandatory, Position=0)][ValidatePattern('^verity-[a-z][a-z0-9-]{2,28}$')][string]$Site,
    [Parameter(Mandatory, Position=1)][string]$Action,
    [Parameter(Position=2)][string]$Value,
    [switch]$Rehearsal,
    [switch]$ProductRehearsal,
    [switch]$V2Rehearsal,
    [ValidateRange(1024,65532)][int]$Port,
    [ValidateRange(0,252)][int]$Subnet,
    [string]$Certificates,
    [switch]$Identity,
    [int]$PostingPort,
    [string]$RestoreSubnet,
    [string]$Distribution = 'FedoraLinux-42'
)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    $prefix = @('-d', $Distribution, '--')
    $stores = @($Rehearsal,$ProductRehearsal,$V2Rehearsal) | Where-Object { $_ }
    if (@($stores).Count -gt 1) { throw 'Choose a single rehearsal trust store' }
    if ($Rehearsal -or $ProductRehearsal -or $V2Rehearsal) {
        $linuxHome = wsl.exe @prefix printenv HOME
        if ($LASTEXITCODE -ne 0 -or $linuxHome -notmatch '^/home/[^/]+$') {
            throw 'Could not locate the Fedora operator account'
        }
        $store = if ($V2Rehearsal) { 'verity-v2-f474653' } elseif ($ProductRehearsal) { 'verity-product-a963029' } else { 'verity-rehearsal-9535cbb' }
        $prefix += @('env', "VERITY_TRUST_STORE=$linuxHome/.local/share/$store")
    }
    $prefix += @('python3','-Bu','scripts/site.py',$Site)
    if ($Action -eq 'preflight' -or $Action -eq 'install') {
        $mem = (Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory
        $free = (Get-PSDrive -Name $env:SystemDrive.TrimEnd(':')).Free
        Write-Host "Available Windows memory $([math]::Round($mem/1MB,1)) GiB. Disk free $([math]::Round($free/1GB,1)) GiB."
        if ($Action -eq 'install') {
            $homePath = wsl.exe -d $Distribution -- printenv HOME
            if ($LASTEXITCODE -ne 0) { throw 'Could not identify the Fedora home directory' }
            wsl.exe -d $Distribution -- test -f "$homePath/.local/share/verity-sites/$Site/site.json"
            $newSite = $LASTEXITCODE -ne 0
            $basePort = if ($Port) { $Port } else { 58670 }
            $ports = $basePort..($basePort+3)
            $listeners = [Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners()
            if ($newSite -and ($listeners | Where-Object { $_.Port -in $ports })) {
                throw 'Port block in use. Choose another base port.'
            }
        }
    }
    if ($Action -in ('links','browser-setup','open')) {
        $public = wsl.exe @prefix public
        if ($LASTEXITCODE -ne 0) { throw 'Failed to validate public site metadata' }
        $meta = $public | ConvertFrom-Json
        if ($meta.site -cne $Site -or $meta.sha256 -cnotmatch '^[0-9a-f]{64}$') { throw 'Wrong site certificate' }
        $directory = Join-Path $env:LOCALAPPDATA "VERITY\$Site\$($meta.sha256)"
        $profileDir = Join-Path $directory 'profile'
        [void][IO.Directory]::CreateDirectory($profileDir)
        $file = Join-Path $directory 'site-ca.crt'
        if (-not (Test-Path -LiteralPath $file)) {
            $stream = [IO.File]::Open($file,'CreateNew','Write','None')
            try {
                $bytes = [Convert]::FromBase64String($meta.der)
                $stream.Write($bytes,0,$bytes.Length)
            } finally { $stream.Dispose() }
        }
        if ((Get-FileHash -Algorithm SHA256 -LiteralPath $file).Hash -ne $meta.sha256) {
            throw 'Public certificate fingerprint changed'
        }
        $base = "https://127.0.0.1:$([int]$meta.port)/console/index.html"
        $grafana = "https://127.0.0.1:$([int]$meta.port + 3)/d/verity-operations"
        Write-Host "Console $base"
        Write-Host "Dashboard $grafana"
        Write-Host "Public certificate $file"
        if ($Action -eq 'links') { return }
        $firefox = Join-Path $env:ProgramFiles 'Mozilla Firefox\firefox.exe'
        if (-not (Test-Path -LiteralPath $firefox)) { throw 'Use links and the documented browser trust procedure' }
        $browserArgs = @('-no-remote','-profile',('"' + $profileDir + '"'))
        if ($Action -eq 'browser-setup') {
            Write-Host 'Import the public certificate under Certificates > View Certificates > Authorities, then close this Firefox instance.'
            $browserArgs += 'about:preferences#privacy'
        } else {
            $browserArgs += @($base,$grafana)
        }
        Start-Process -FilePath $firefox -ArgumentList $browserArgs
        return
    }
    $options = @($Action)
    if ($Value) { $options += $Value }
    if ($Port) { $options += @('--port', $Port) }
    if ($PSBoundParameters.ContainsKey('Subnet')) { $options += @('--subnet', $Subnet) }
    if ($Certificates) { $options += @('--certificates', $Certificates) }
    if ($Identity) { $options += '--identity' }
    if ($PostingPort) { $options += @('--posting-port', $PostingPort) }
    if ($RestoreSubnet) { $options += @('--restore-subnet', $RestoreSubnet) }
    wsl.exe @prefix @options
    if ($LASTEXITCODE -ne 0) { throw "Site action $Action failed (exit $LASTEXITCODE)" }
} finally { Pop-Location }
