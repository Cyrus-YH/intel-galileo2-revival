#Requires -Version 5.1
[CmdletBinding()]
param(
    [ValidateSet('Blink', 'BlinkSerial', 'SerialCheck', 'G2Test')]
    [string]$Sketch = 'BlinkSerial',
    [ValidateSet('Gen2', 'Gen1')][string]$Board = 'Gen2',
    [string]$Cli = $env:ARDUINO_CLI,
    [string]$Cache = $env:GALILEO_CACHE,
    [switch]$Install,
    [switch]$Offline,
    [switch]$EnableConsole,
    [switch]$Upload,
    [switch]$NoExternalSignals,
    [ValidatePattern('^COM[0-9]+$')][string]$Port
)
$ErrorActionPreference = 'Stop'
if ($Board -eq 'Gen1' -and $Sketch -ne 'SerialCheck') { throw 'Only SerialCheck targets Gen1.' }
if ($EnableConsole -and $Sketch -ne 'BlinkSerial') { throw '-EnableConsole needs BlinkSerial.' }
if ($Upload -and $Sketch -eq 'G2Test' -and !$NoExternalSignals) {
    throw 'Disconnect all shields and signal wires first. Then pass -NoExternalSignals.'
}
if ($Offline -and !$Install) { throw 'Use -Offline with -Install to reuse a populated cache.' }

$root = (Resolve-Path -LiteralPath "$PSScriptRoot\..\..").Path
if (!$Cache) { $Cache = Join-Path $root '.local\arduino' }
$Cache = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Cache)
if (!$Cli) {
    $command = Get-Command arduino-cli.exe -ErrorAction SilentlyContinue
    if ($command) { $Cli = $command.Source }
    foreach ($folder in @($env:ProgramFiles, "$env:LOCALAPPDATA\Programs")) {
        if ($Cli) { break }
        $candidate = "$folder\Arduino IDE\resources\app\lib\backend\resources\arduino-cli.exe"
        if (Test-Path -LiteralPath $candidate -PathType Leaf) { $Cli = $candidate }
    }
}
if (!$Cli -or !(Test-Path -LiteralPath $Cli -PathType Leaf)) {
    throw 'Install arduino-cli on PATH or set ARDUINO_CLI to its full executable path.'
}
$index = 'https://raw.githubusercontent.com/maxgerhardt/arduino-Intel-i586-revive/refs/heads/main/package_inteli586_index.json'
$data = Join-Path $Cache 'data'
$core = '1.6.7+1.0'
$target = if ($Board -eq 'Gen1') { 'izmir_fd' } else { 'izmir_fg' }
$variant = if ($EnableConsole) { 'console' } else { 'default' }
$build = Join-Path $Cache "build\$target\$Sketch-$variant"
$source = Join-Path $root "firmware\$Sketch"
$common = @('--additional-urls', $index, '--no-color')
$envMap = @{
    ARDUINO_DIRECTORIES_DATA = $data
    ARDUINO_DIRECTORIES_DOWNLOADS = "$data\staging"
    ARDUINO_DIRECTORIES_USER = "$Cache\sketchbook"
    ARDUINO_BUILD_CACHE_PATH = "$Cache\compiled"
}
$previous = @{}
try {
    foreach ($name in $envMap.Keys) {
        $previous[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
        [Environment]::SetEnvironmentVariable($name, $envMap[$name], 'Process')
        New-Item -ItemType Directory -Path $envMap[$name] -Force | Out-Null
    }
    if ($Install) {
        if (!$Offline) {
            & $Cli core update-index @common
            if ($LASTEXITCODE) { throw 'Index update failed. See docs/windows.md for the cache layout.' }
        }
        $json = Join-Path $data 'package_inteli586_index.json'
        $package = (Get-Content -LiteralPath $json -Encoding UTF8 -Raw | ConvertFrom-Json).packages |
            Where-Object name -eq 'Intel'
        $platform = $package.platforms | Where-Object { $_.architecture -eq 'i586' -and $_.version -eq $core }
        if (@($platform).Count -ne 1) { throw "Missing Intel:i586@$core platform." }
        $archives = @($platform)
        foreach ($tool in $platform.toolsDependencies) {
            $spec = $package.tools | Where-Object { $_.name -eq $tool.name -and $_.version -eq $tool.version }
            $archives += @($spec.systems | Where-Object host -eq 'i686-mingw32')
        }
        $expected = @{
            'corelibs-galileo-1.6.7.tar.gz' = '9d59c10e964cdd9395be0295fbfc59eda86cb5fc78cb230d1e8f1ced14d126a3'
            'galileo-toolchain-20150323-windows.zip' = '821eb290d7c668c1caa74da30903c13843edc746d41508b35161622ae6279b56'
            'intel-arduino-tools-20150316-windows.zip' = 'c32d1ae4cde190242eef95122d20dbcb5da226e7de6c567079a1c8c292267ae5'
        }
        foreach ($archive in $archives) {
            $file = $archive.archiveFileName
            if (!$expected.ContainsKey($file) -or $archive.checksum -ne "SHA-256:$($expected[$file])") {
                throw "Unexpected package or checksum in Intel index: $file"
            }
            $cached = Join-Path $data "staging\packages\$file"
            if (Test-Path -LiteralPath $cached -PathType Leaf) {
                if ((Get-FileHash -LiteralPath $cached -Algorithm SHA256).Hash -ne $expected[$file]) {
                    throw "Corrupt cache entry: $file"
                }
            } elseif ($Offline) { throw "Missing offline archive: $file" }
            $expected.Remove($file)
        }
        if ($expected.Count) { throw 'Missing Intel tools in package index.' }
        & $Cli core install "Intel:i586@$core" @common
        if ($LASTEXITCODE) { throw 'Core installation failed. Check the legacy archive URLs or use a verified cache.' }
    }
    if (!(Test-Path -LiteralPath "$data\packages\Intel\hardware\i586\$core\platform.txt")) {
        throw "Missing Intel:i586@$core. Run this script with -Install first."
    }
    $options = @('--fqbn', "Intel:i586:$target") + $common
    $flags = @()
    if ($EnableConsole) {
        Write-Warning 'This firmware grants unauthenticated USB shell access as UID 65534. Use only on a trusted bench.'
        $flags = @('--build-property', 'build.extra_flags=-DGALILEO_ENABLE_CONSOLE=1')
    }
    & $Cli compile @options @flags --build-path $build --jobs 4 $source
    if ($LASTEXITCODE) { throw "Compilation failed for $Sketch ($Board)." }
    $elf = Join-Path $build "$Sketch.ino.elf"
    $bytes = [IO.File]::ReadAllBytes($elf)
    if ($bytes.Length -lt 52 -or [BitConverter]::ToString($bytes,0,6) -ne '7F-45-4C-46-01-01' -or
        [BitConverter]::ToUInt16($bytes,18) -ne 3) { throw 'Expected an x86 ELF32 executable.' }
    Write-Output "Built $elf ($($bytes.Length) bytes)"
    if ($Upload) {
        $device = & "$PSScriptRoot\galileo-port.ps1" -Preferred $Port
        Write-Warning "Replacing the current sketch on $device with $Sketch ($Board)."
        & $Cli upload @options --port $device --input-dir $build $source
        if ($LASTEXITCODE) { throw 'Upload failed.' }
    }
} finally {
    foreach ($name in $previous.Keys) {
        [Environment]::SetEnvironmentVariable($name, $previous[$name], 'Process')
    }
}
