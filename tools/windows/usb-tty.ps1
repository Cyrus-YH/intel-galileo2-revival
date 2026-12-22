param([switch]$SelfTest,[switch]$Resume)
$ErrorActionPreference='Stop'
$port=& "$PSScriptRoot\galileo-port.ps1"
$s=[IO.Ports.SerialPort]::new($port,115200,'None',8,'One')
$s.ReadTimeout=5000
$s.WriteTimeout=1000
$s.DtrEnable=$true

$s.Encoding=[Text.UTF8Encoding]::new($false)
function Read-GalileoUntil([string]$pattern,[int]$timeout=4000) {
  $timer=[Diagnostics.Stopwatch]::StartNew()
  $text=''
  do {
    $text+=$s.ReadExisting()
    if ($text -match $pattern) {return $text}
    Start-Sleep -Milliseconds 12
  } while ($timer.ElapsedMilliseconds -lt $timeout)
  throw "Timed out waiting for $pattern. Received $text"
}
function Test-GalileoInput([string]$keys,[string]$expect) {
  $s.Write($keys)
  $response=Read-GalileoUntil 'galileo\$ (\x1b\[[0-9;?]*[a-zA-Z])*\z'
  Write-Host $response
  if ($response -notmatch $expect) { throw "Missing: $expect" }
}
function Convert-GalileoKey($key) {
  $esc=[char]27
  $special=@{UpArrow='[A';DownArrow='[B';RightArrow='[C';LeftArrow='[D';Home='[H';End='[F';Insert='[2~';Delete='[3~';PageUp='[5~';PageDown='[6~';F1='OP';F2='OQ';F3='OR';F4='OS'}
  $name=$key.Key.ToString()
  if ($special.ContainsKey($name)) {return "$esc"+$special[$name]}
  if ($name -eq 'Backspace') {return [string][char]127}
  if ($name -eq 'Enter') {return "`r"}
  if (($key.Modifiers -band [ConsoleModifiers]::Control) -and $name -match '^[A-Z]$') {
    return [string][char]([int]$key.Key-64)
  }
  if ([int]$key.KeyChar -ne 0) {return [string]$key.KeyChar}
  return ''
}
$raw=$false
$started=$false
try {
  $cols=80; $rows=24
  if (!$SelfTest) {
    if ([Console]::IsInputRedirected) {throw 'Use an interactive VS Code terminal.'}
    $cols=[Math]::Max(20,[Math]::Min(500,[Console]::WindowWidth))
    $rows=[Math]::Max(5,[Math]::Min(250,[Console]::WindowHeight))
    if (!('GalileoVT' -as [type])) {
    Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class GalileoVT {
    [DllImport("kernel32.dll")] public static extern IntPtr GetStdHandle(int id);
    [DllImport("kernel32.dll")] public static extern bool GetConsoleMode(IntPtr h, out uint mode);
    [DllImport("kernel32.dll")] public static extern bool SetConsoleMode(IntPtr h, uint mode);
}
'@
    }
    $handle=[GalileoVT]::GetStdHandle(-11)
    [uint32]$mode=0
    if (![GalileoVT]::GetConsoleMode($handle,[ref]$mode) -or ![GalileoVT]::SetConsoleMode($handle,($mode -bor 5))) {throw 'VT output unavailable. Use Windows Terminal or VS Code.'}
    $ctrl=[Console]::TreatControlCAsInput
    $raw=$true
    [Console]::TreatControlCAsInput=$true
  }
  $s.Open()
  Start-Sleep -Milliseconds 250
  $s.DiscardInBuffer()
  Write-Host "Galileo USB $port / $cols x $rows / exit to leave / Ctrl+] to detach"
  if (!$Resume) {
    $s.WriteLine("TTY $cols $rows")
    $greeting=Read-GalileoUntil 'galileo\$ |ERR COMMAND|END CONSOLE'
    [Console]::Write($greeting)
    if ($greeting -notmatch 'galileo\$ ') {throw 'Build BlinkSerial with -EnableConsole on a trusted USB connection.'}
    $started=$true
  }
  if ($SelfTest) {
    if ($Resume) {throw 'Self-test requires a fresh terminal'}
    if ($greeting -match 'job control turned off|WARN') { throw 'No job control' }
    Test-GalileoInput "id`r" 'uid=65534'
    Test-GalileoInput "uname -m`r" 'i586'
    $s.Write("sleep 15`r")
    Start-Sleep -Milliseconds 350
    Test-GalileoInput ([string][char]26) 'Stopped|Suspended'
    Test-GalileoInput "jobs`r" 'Stopped|Suspended'
    Test-GalileoInput "bg`r" 'sleep'
    Test-GalileoInput "jobs`r" 'Running'
    $s.Write("fg`r")
    Start-Sleep -Milliseconds 350
    Test-GalileoInput ([string][char]3) 'sleep'
    Test-GalileoInput "jobs`r" '^(?![\s\S]*sleep)'
    $s.Write("exit`r")
    Write-Host (Read-GalileoUntil 'END CONSOLE\r?\n')
    $started=$false
    $s.WriteLine('STATUS')
    Write-Host (Read-GalileoUntil 'MODE=.*EDGES=\d+\r?\n')
    Write-Host 'PASS USB terminal job control'
  } else {
    $tail=''
    while ($true) {
      $chunk=$s.ReadExisting()
      if ($chunk) {
        [Console]::Write($chunk)
        $tail+=$chunk
        if ($tail -match 'END CONSOLE\r?\n\z') {break}
        if ($tail.Length -gt 100) {$tail=$tail.Substring($tail.Length-100)}
      }
      if ([Console]::KeyAvailable) {
        $key=[Console]::ReadKey($true)
        if ([int]$key.KeyChar -eq 29 -or ($key.Key.ToString() -eq 'Oem6' -and ($key.Modifiers -band [ConsoleModifiers]::Control))) {
          Write-Host "`nDetached. Reconnect with -Resume."
          break
        }
        $data=Convert-GalileoKey $key
        if ($data) {$s.Write($data)}
      } else {Start-Sleep -Milliseconds 5}
    }
  }
} finally {
  if ($SelfTest -and $started -and $s.IsOpen) {try {$s.Write([string][char]3);Start-Sleep -Milliseconds 100;$s.Write("exit`r")}catch{}}
  $s.Dispose()
  if ($raw) {
    [Console]::TreatControlCAsInput=$ctrl
    [void][GalileoVT]::SetConsoleMode($handle,$mode)
  }
}
