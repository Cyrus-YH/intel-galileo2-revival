$ErrorActionPreference='Stop'
$port=& "$PSScriptRoot\galileo-port.ps1"
$s=[IO.Ports.SerialPort]::new($port,115200,'None',8,'One')
$s.ReadTimeout=5000
$s.WriteTimeout=1000
$s.DtrEnable=$true
try {
 $s.Open()
 Start-Sleep -Milliseconds 300
 $s.DiscardInBuffer()
 $s.WriteLine("INFO")
 $lines=@("$(Get-Date -Format o) $port")
 for ($i=0;$i -lt 1000;$i++) {
   $line=$s.ReadLine().TrimEnd()
   if($line -eq 'ERR COMMAND'){throw 'Upload current BlinkSerial with INFO first.'}
   $lines+=$line
   if($line -eq 'END LINUX'){break}
 }
 $lines
 if($lines -notcontains '[Done]' -or $lines -notcontains 'END LINUX' -or $lines -match '^ERROR '){throw 'Incomplete report'}
 $out=Join-Path $PSScriptRoot '..\..\.local\reports'
 New-Item -Path $out -ItemType Directory -Force | Out-Null
 $lines | Set-Content -LiteralPath (Join-Path $out 'linux-report.txt') -Encoding UTF8
 $s.WriteLine('STATUS')
 $s.ReadLine()
} finally { $s.Dispose() }
