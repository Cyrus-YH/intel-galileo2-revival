param([ValidatePattern('^COM[0-9]+$')][string]$Port,[switch]$Ping)
$ErrorActionPreference='Stop'
$Port=& "$PSScriptRoot\galileo-port.ps1" -Preferred $Port
"PASS Galileo USB $Port"
foreach ($i in 1..3) {
    $s=[IO.Ports.SerialPort]::new($Port,115200,'None',8,'One')
    $s.DtrEnable=$true
    $s.WriteTimeout=1000
    try {
        $s.Open()
        Start-Sleep -Milliseconds 800
        $rx=$s.ReadExisting()
        "PASS open $i/3 115200 8N1 CTS=$($s.CtsHolding) DSR=$($s.DsrHolding) CD=$($s.CDHolding) RX=$($rx.Length)"
        if ($Ping) {
            $id=[guid]::NewGuid().ToString('N').Substring(0,8)
            $s.Write("`nPING $id`n")
            $timer=[Diagnostics.Stopwatch]::StartNew()
            $reply=''
            do {
                Start-Sleep -Milliseconds 25
                $reply+=$s.ReadExisting()
            } until ($reply -match "(?m)^PONG $id`r?`n" -or $timer.ElapsedMilliseconds -ge 3000)
            if ($reply -notmatch "(?m)^PONG $id`r?`n") { throw 'No matching PONG within 3 seconds. Check SerialCheck installation.' }
            "PASS PONG $id after $($timer.ElapsedMilliseconds) ms"
        }
    } finally { $s.Dispose() }
    Start-Sleep -Milliseconds 300
}
if (!$Ping) { 'SKIP PING/PONG (requires SerialCheck)' }
