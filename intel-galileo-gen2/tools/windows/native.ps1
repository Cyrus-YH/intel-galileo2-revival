#Requires -Version 5.1
param([string]$Zig = $env:ZIG_EXE, [switch]$Upload, [string]$Cache = $env:GALILEO_CACHE)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath "$PSScriptRoot\..\..").Path
if (!$Zig) { $Zig = (Get-Command zig.exe -ErrorAction Stop).Source }
if (!$Cache) { $Cache = Join-Path $root '.local\arduino' }
$Cache = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Cache)
$out = Join-Path $Cache 'native'
New-Item -Path $out -ItemType Directory -Force | Out-Null
$elf = Join-Path $out 'SerialCheck.elf'
$flags = @('-target', 'x86-linux-musl', '-mcpu=i586', '-Os', '-static', '-nostdlib',
           '-nostdinc++', '-fno-stack-protector', '-fno-exceptions', '-fno-rtti',
           '-fno-pic', '-fno-builtin', '-Wl,-e,_start', '-s')
& $Zig cc @flags "$root\firmware\native\serial.cpp" -o $elf
if ($LASTEXITCODE) { throw 'Zig compilation failed.' }
$b = [IO.File]::ReadAllBytes($elf)
if ($b.Length -lt 52 -or [BitConverter]::ToString($b,0,6) -ne '7F-45-4C-46-01-01' -or
    [BitConverter]::ToUInt16($b,18) -ne 3) { throw 'Expected an x86 ELF32 executable.' }
Write-Output "Built $elf ($($b.Length) bytes)"
if ($Upload) {
    $uploader = Join-Path $Cache 'data\packages\Intel\tools\sketchUploader\1.6.3+1.0'
    $bin = Join-Path $uploader 'x86\bin'
    if (!(Test-Path -LiteralPath "$bin\bash.exe")) { throw 'Run arduino.ps1 -Install first.' }
    $device = & "$PSScriptRoot\galileo-port.ps1"
    & "$PSScriptRoot\test.ps1" -Port $device
    Write-Warning "Replacing the current sketch on $device with native SerialCheck."
    # Intel's script splits the file name on / and does not quote it.
    Push-Location -LiteralPath $out
    try {
        & "$bin\bash.exe" --noprofile "$uploader\clupload\cluploadGalileo_win.sh" $bin 'SerialCheck.elf' $device
        if ($LASTEXITCODE) { throw 'Upload failed.' }
    } finally {
        Pop-Location
    }
    Start-Sleep -Seconds 4
    & "$PSScriptRoot\test.ps1" -Port $device -Ping
}
