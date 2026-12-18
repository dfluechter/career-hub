[CmdletBinding()]
param(
    [string]$TaskName = "CareerHub-GmailImport",

    [ValidateRange(1, 24)]
    [int]$IntervalHours = 2,

    [ValidateRange(1, 200)]
    [int]$MaxResults = 25,

    [switch]$Unregister
)

$ErrorActionPreference = "Stop"

if ($Unregister) {
    if (Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue) {
        Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
        Write-Host "Geplante Aufgabe '$TaskName' wurde entfernt."
    }
    else {
        Write-Host "Geplante Aufgabe '$TaskName' existiert nicht."
    }
    exit 0
}

$runnerScript = Join-Path $PSScriptRoot "run_gmail_import.ps1"
if (-not (Test-Path -LiteralPath $runnerScript)) {
    throw "Runner-Skript nicht gefunden: $runnerScript"
}

$powershellExe = (Get-Command powershell.exe -ErrorAction Stop).Source
$argument = "-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$runnerScript`" -MaxResults $MaxResults"

$action = New-ScheduledTaskAction -Execute $powershellExe -Argument $argument
$trigger = New-ScheduledTaskTrigger `
    -Once `
    -At (Get-Date).AddMinutes(2) `
    -RepetitionInterval (New-TimeSpan -Hours $IntervalHours) `
    -RepetitionDuration (New-TimeSpan -Days 3650)

$settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable `
    -MultipleInstances IgnoreNew

Register-ScheduledTask `
    -TaskName $TaskName `
    -Action $action `
    -Trigger $trigger `
    -Settings $settings `
    -Description "Periodischer Career Hub Gmail-Jobimport (alle $IntervalHours Stunden, non-interactive)." `
    -Force | Out-Null

Write-Host "Geplante Aufgabe '$TaskName' wurde registriert (alle $IntervalHours Stunden, MaxResults=$MaxResults)."
Write-Host "Logs werden geschrieben nach: $(Join-Path (Split-Path -Parent $PSScriptRoot) 'logs\gmail-import.log')"
