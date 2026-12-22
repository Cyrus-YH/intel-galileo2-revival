param([string]$Preferred)
$ErrorActionPreference='Stop'
$devices=@(Get-PnpDevice -PresentOnly -Class Ports | Where-Object {
  $_.Status -eq 'OK' -and $_.InstanceId -match '^USB\\VID_8086&PID_(BABE|DEAD&MI_00)\\'
} | ForEach-Object {
  if ($_.FriendlyName -match '\((COM[0-9]+)\)') {
    $name=$Matches[1]
    if (!$Preferred -or $name -eq $Preferred) { $name }
  }
})
if ($devices.Count -ne 1) {throw 'Connect exactly one Galileo USB CLIENT (8086:BABE or 8086:DEAD MI_00).'}
$devices[0]
