function Start-VerityWslLifetime([string]$Distro) {
    # The Windows client can spend minutes between WSL calls. Keep stdin open
    # for the life of this gate, including Maven and Python-only stages.
    $info = [Diagnostics.ProcessStartInfo]::new('wsl.exe')
    foreach ($arg in '-d', $Distro, '--', 'cat') { $info.ArgumentList.Add($arg) }
    $info.UseShellExecute = $false
    $info.CreateNoWindow = $true
    $info.RedirectStandardInput = $true
    $process = [Diagnostics.Process]::Start($info)
    if ($process.WaitForExit(250)) {
        $process.Dispose()
        throw 'Cannot establish WSL lifetime for the local gate'
    }
    return $process
}

function Stop-VerityWslLifetime($Process) {
    if ($null -eq $Process) { return }
    try {
        $Process.StandardInput.Close()
        if (!$Process.WaitForExit(5000)) { $Process.Kill() }
    } finally {
        $Process.Dispose()
    }
}
