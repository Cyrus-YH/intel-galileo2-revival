#Requires -Version 5.1
param([switch]$NoExternalSignals, [ValidatePattern('^COM[0-9]+$')][string]$Port)
$ErrorActionPreference = 'Stop'
if (!$NoExternalSignals) {
    throw 'G2Test drives all signal pins. Remove shields and wiring before passing -NoExternalSignals.'
}
$device = & "$PSScriptRoot\galileo-port.ps1" -Preferred $Port
$serial = [IO.Ports.SerialPort]::new($device, 115200, 'None', 8, 'One')
$serial.DtrEnable = $true
$serial.WriteTimeout = 1000
try {
    $serial.Open()
    Start-Sleep -Milliseconds 500
    $serial.DiscardInBuffer()
    $serial.Write('!')
    $reply = ''
    $timer = [Diagnostics.Stopwatch]::StartNew()
    while ($reply -notmatch '(?m)^DONE G2\r?\n') {
        if ($timer.Elapsed.TotalSeconds -gt 30 -or $reply.Length -gt 8192) {
            throw 'No complete reply. G2Test runs once per sketch start. Check the installed sketch.'
        }
        Start-Sleep -Milliseconds 100
        $reply += $serial.ReadExisting()
    }
    if ($reply -notmatch '(?m)^START G2\r?$') { throw 'Missing START G2 marker.' }
    $out = Join-Path $PSScriptRoot '..\..\.local\reports'
    New-Item -ItemType Directory -Force -Path $out | Out-Null
    $file = Join-Path $out "pins-$(Get-Date -Format yyyyMMdd-HHmmss).txt"
    Set-Content -LiteralPath $file -Encoding ASCII -Value $reply
    Write-Output $reply
    Write-Output "Saved $file. Install the intended sketch again before reconnecting peripherals."
} finally {
    $serial.Dispose()
}
