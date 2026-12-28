$ErrorActionPreference = 'Stop'
if (Get-Process -Name BlackOps3 -ErrorAction SilentlyContinue) {
    throw 'BO3 is already running. The current session has been left alone.'
}
$steam = Join-Path ${env:ProgramFiles(x86)} 'Steam\steam.exe'
if (-not (Test-Path -LiteralPath $steam -PathType Leaf)) {
    throw 'Steam executable not found.'
}
$arguments = @('-applaunch', '311210', '+set', 'fs_game', 'zk_ripper_w',
    '+set', 'developer', '2', '+set', 'logfile', '2', '+devmap', 'zm_fd_range')
Start-Process -FilePath $steam -ArgumentList $arguments -WindowStyle Hidden
