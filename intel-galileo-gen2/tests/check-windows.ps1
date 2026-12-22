#Requires -Version 5.1
# Validate PowerShell parsing, task wiring and preflight failures with no hardware.
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath "$PSScriptRoot\..").Path
$folder = Join-Path $root 'tools\windows'
$scripts = Get-ChildItem -LiteralPath $folder -File -Filter '*.ps1'
foreach ($script in $scripts) {
    $tokens = $null
    $errors = $null
    $null = [Management.Automation.Language.Parser]::ParseFile($script.FullName, [ref]$tokens, [ref]$errors)
    if ($errors.Count) { throw "$($script.Name): $($errors[0].Message)" }
}

function Assert-GalileoRejection([scriptblock]$Command, [string]$Message) {
    try {
        & $Command
    } catch {
        if ($_.Exception.Message -notmatch $Message) { throw }
        return
    }
    throw "Expected an error matching $Message"
}

$absent = Join-Path $root '.local\missing-cli-for-preflight.exe'
Assert-GalileoRejection { & "$folder\arduino.ps1" -Cli $absent -Board Gen1 } 'Only SerialCheck'
Assert-GalileoRejection { & "$folder\arduino.ps1" -Cli $absent -Sketch Blink -EnableConsole } 'needs BlinkSerial'
Assert-GalileoRejection { & "$folder\arduino.ps1" -Cli $absent -Sketch G2Test -Upload } 'Disconnect all shields'
Assert-GalileoRejection { & "$folder\arduino.ps1" -Cli $absent -Offline } 'with -Install'
Assert-GalileoRejection { & "$folder\read-hardware.ps1" } 'Remove shields'
Assert-GalileoRejection { & "$folder\test-blink-serial.ps1" -Command 'BLINK 19' } 'interval'
Assert-GalileoRejection { & "$folder\test-blink-serial.ps1" -Command 'BLINK 60001' } 'interval'
Assert-GalileoRejection { & "$folder\test-blink-serial.ps1" -Command 'BAD' } 'Use ON'

$tasks = (Get-Content -LiteralPath "$root\.vscode\tasks.json" -Encoding UTF8 -Raw | ConvertFrom-Json).tasks
foreach ($task in $tasks) {
    $path = $task.args[3].Replace('${workspaceFolder}', $root)
    $params = (Get-Command -Name $path -ErrorAction Stop).Parameters
    foreach ($entry in ($task.args | Select-Object -Skip 4)) {
        if ($entry -like '-*' -and !$params.ContainsKey($entry.Substring(1))) {
            throw "Unsupported parameter $entry in $($task.label)"
        }
    }
}
Write-Output "PASS $($scripts.Count) PowerShell scripts, 8 preflight checks and $($tasks.Count) VS Code tasks."
