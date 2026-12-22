param([string]$Command)
$ErrorActionPreference='Stop'
if ($Command -and $Command -cnotmatch '^(ON|OFF|STATUS|BLINK [0-9]{1,5})\z') {
  throw 'Use ON, OFF, STATUS or BLINK 20..60000'
}
if ($Command -cmatch '^BLINK ([0-9]+)$' -and ([int]$Matches[1] -lt 20 -or [int]$Matches[1] -gt 60000)) {
  throw 'Use a BLINK interval from 20 to 60000 ms.'
}
$port=& "$PSScriptRoot\galileo-port.ps1"
$s=[IO.Ports.SerialPort]::new($port,115200,'None',8,'One')
$s.ReadTimeout=2000
$s.WriteTimeout=1000
$s.DtrEnable=$true
function Invoke-LedCommand([string]$line,[string]$pattern) {
  $s.WriteLine($line)
  $reply=$s.ReadLine().Trim()
  "$(Get-Date -Format HH:mm:ss.fff) $line -> $reply"
  if ($reply -cnotmatch $pattern) {throw "Expected $pattern, received $reply"}
}
try {
  $s.Open()
  Start-Sleep -Milliseconds 300
  $s.DiscardInBuffer()
  if ($Command) {
    Invoke-LedCommand $Command '^MODE='
    return
  }
  "$(Get-Date -Format o) $port 115200 8N1"
  try {
    Invoke-LedCommand ON '^MODE=ON MS=0 D13=1 EDGES=0$'
    Start-Sleep -Milliseconds 170
    Invoke-LedCommand STATUS '^MODE=ON MS=0 D13=1 EDGES=0$'
    Invoke-LedCommand OFF '^MODE=OFF MS=0 D13=0 EDGES=0$'
    Invoke-LedCommand 'BLINK 0' '^ERR BLINK'
    Invoke-LedCommand 'BAD' '^ERR COMMAND'
    Invoke-LedCommand STATUS '^MODE=OFF MS=0 D13=0 EDGES=0$'
    foreach ($ms in 100,1000) {
      Invoke-LedCommand "BLINK $ms" "^MODE=BLINK MS=$ms D13=1 EDGES=0$"
      $watch=[Diagnostics.Stopwatch]::StartNew()
      foreach ($edge in 1..3) {
        $target=$ms*($edge+0.45)
        Start-Sleep -Milliseconds ([Math]::Max(0.0,$target-$watch.ElapsedMilliseconds))
        $pin=1-($edge%2)
        Invoke-LedCommand STATUS "^MODE=BLINK MS=$ms D13=$pin EDGES=$edge$"
      }
    }
  } finally {
    Invoke-LedCommand 'BLINK 1000' '^MODE=BLINK MS=1000 D13=1 EDGES=0$'
  }
  'PASS BlinkSerial'
} finally { $s.Dispose() }
