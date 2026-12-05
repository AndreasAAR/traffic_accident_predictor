# PowerShell script to register SMHI Forecast Fetcher in Windows Task Scheduler
# SMHI snow1g forecasts update approximately every 3 hours.
# This script configures a scheduled task to run every 3 hours with StartWhenAvailable,
# so if the laptop was sleeping or powered off, it immediately catches up on wake.

param (
    [string]$TaskName = "SMHIForecastFetcher",
    [int]$IntervalHours = 3,
    [string]$PythonExe = ""
)

if (-not $PythonExe -or $PythonExe -eq "python") {
    $PythonCmd = (Get-Command python -ErrorAction SilentlyContinue)
    if ($PythonCmd) {
        $PythonExe = $PythonCmd.Source
    } else {
        $PythonExe = "python.exe"
    }
}

$RepoRoot = Split-Path -Parent $PSScriptRoot
$ScriptPath = Join-Path $RepoRoot "ingestion\smhi_forecast_fetcher.py"

Write-Host "Configuring Windows Scheduled Task '$TaskName'..."
Write-Host "Target script: $ScriptPath"
Write-Host "Interval: Every $IntervalHours hours"

# Action: Run via python in the repo working directory
$Action = New-ScheduledTaskAction -Execute $PythonExe -Argument "`"$ScriptPath`"" -WorkingDirectory $RepoRoot

# Trigger 1: Repeat every IntervalHours indefinitely
$TriggerRepeat = New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Hours $IntervalHours) -RepetitionDuration (New-TimeSpan -Days 3650)

# Trigger 2: Also run upon user logon (ensures fresh forecast immediately after laptop boot/login)
$TriggerLogon = New-ScheduledTaskTrigger -AtLogon

# Settings:
# - StartWhenAvailable: Executes as soon as possible if a scheduled run was missed
# - AllowStartIfOnBatteries / DontStopIfGoingOnBatteries: Ensures laptop battery operation does not block execution
$Settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries

Register-ScheduledTask `
    -TaskName $TaskName `
    -Action $Action `
    -Trigger @($TriggerRepeat, $TriggerLogon) `
    -Settings $Settings `
    -User $env:USERNAME `
    -Description "Fetches SMHI 10-day meteorological forecasts every $IntervalHours hours and archives timestamped snapshots." `
    -Force

Write-Host "Scheduled task '$TaskName' created successfully!"
Write-Host "It will run every $IntervalHours hours and on logon."
