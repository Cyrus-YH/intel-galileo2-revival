param([switch]$SelfTest)
$ErrorActionPreference='Stop'
$port=& "$PSScriptRoot\galileo-port.ps1"
$s=[IO.Ports.SerialPort]::new($port,115200,'None',8,'One')
$s.ReadTimeout=5000
$s.WriteTimeout=1000
$s.DtrEnable=$true

function Read-GalileoReply {
  $timer=[Diagnostics.Stopwatch]::StartNew()
  $reply=''
  while ($timer.ElapsedMilliseconds -lt 15000) {
    $chunk=$s.ReadExisting()
    if (!$chunk) { Start-Sleep -Milliseconds 15; continue }
    $reply+=$chunk
    if ($reply -match '(galileo\$ |more> |END CONSOLE\r?\n|ERR COMMAND\r?\n|ERR TTY [A-Z]+\r?\n|MODE=[^\r\n]+\r?\n)\z') { return $reply }
    if ($reply.Length -gt 65536) {throw 'Output too long. Limit output with head.'}
  }
  throw "No prompt in 15 seconds. Reconnect after the command completes. Last output: $reply"
}
function Write-GalileoOutput([string]$body) {
  # Display printable output only, leaving terminal control to the host.
  [Console]::Write(($body -replace '[^\x20-\x7e\r\n\t]','?'))
}
$active=$false
try {
  $s.Open()
  Start-Sleep -Milliseconds 300
  $s.DiscardInBuffer()
  # Empty input recovers an existing session without executing another command.
  $s.WriteLine('')
  Start-Sleep -Milliseconds 200
  $reply=$s.ReadExisting()
  if ($reply -notmatch '(galileo\$ |more> )\z') {
    $s.WriteLine('CONSOLE')
    $reply=Read-GalileoReply
  }
  if ($reply -notmatch '(galileo\$ |more> )\z') {throw "Console unavailable. Build BlinkSerial with -EnableConsole on a trusted USB connection. $reply"}
  $active=$true
  Write-Host "Galileo Gen 2 / $port / local USB / type exit to return to BlinkSerial"
  Write-GalileoOutput $reply
  $checks=[ordered]@{'id'='uid=65534';'uname -m'='i586';'cd /proc'='galileo\$ ';'pwd'='/proc';'head -n 2 meminfo'='MemTotal:';'ls /sketch'='sketch.elf';'exit'='END CONSOLE'}
  $index=0
  while ($active) {
    if ($SelfTest) {
      if ($index -ge $checks.Count) {throw 'No exit response'}
      $line=@($checks.Keys)[$index++]
      Write-Host $line
    } else {
      $line=[Console]::ReadLine()
      if ($null -eq $line) {break}
      if ($line.Length -gt 240 -or $line -match '[^ -~]') {
        Write-Host 'Use up to 240 printable ASCII characters.'
        Write-GalileoOutput 'galileo$ '
        continue
      }
    }
    $s.WriteLine($line)
    $reply=Read-GalileoReply
    $active=$reply -notmatch 'END CONSOLE\r?\n\z'
    Write-GalileoOutput $reply
    if ($SelfTest -and $reply -notmatch $checks[$line]) {throw "Failed: $line"}
  }
  if (!$active) {
    $s.WriteLine('STATUS')
    $state=Read-GalileoReply
    Write-GalileoOutput $state
    if ($state -notmatch 'MODE=') {throw 'No BlinkSerial status'}
    if ($SelfTest) {Write-Host 'PASS USB console'}
  }
} finally {
  if ($active -and $s.IsOpen) {try {$s.WriteLine('exit')} catch {}}
  $s.Dispose()
}
