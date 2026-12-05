# PowerShell script to register Polisen Events Fetcher in Windows Task Scheduler
# The Polisen API exposes a sliding window of ~500 events.
# This script configures a scheduled task to run every 2 hours using native Windows Python
# with StartWhenAvailable, so missed intervals catch up automatically on boot/wake.

$TaskName = "PolisenDataFetcher"
$IntervalHours = 2

# Dynamically resolve absolute path to python.exe to avoid Task Scheduler PATH lookup failure (0x80070002)
$PythonCmd = (Get-Command python -ErrorAction SilentlyContinue)
if ($PythonCmd) {
    $PythonExe = $PythonCmd.Source
} else {
    $PythonExe = "python.exe"
}

$RepoRoot = Split-Path -Parent $PSScriptRoot
$ScriptPath = Join-Path $RepoRoot "ingestion\polisen_fetcher.py"

Write-Host "Configuring Windows Scheduled Task '$TaskName'..."
Write-Host "Python: $PythonExe"
Write-Host "Target script: $ScriptPath"
Write-Host "Interval: Every $IntervalHours hours"

# Clean up broken/overlapping WSL task if it exists
if (Get-ScheduledTask -TaskName "Polisen Ingestion Daemon" -ErrorAction SilentlyContinue) {
    Write-Host "Unregistering legacy/failing 'Polisen Ingestion Daemon' task..."
    Unregister-ScheduledTask -TaskName "Polisen Ingestion Daemon" -Confirm:$false
}

$Action = New-ScheduledTaskAction -Execute $PythonExe -Argument "`"$ScriptPath`"" -WorkingDirectory $RepoRoot

# Trigger 1: Repeat every 2 hours
$TriggerRepeat = New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Hours $IntervalHours) -RepetitionDuration (New-TimeSpan -Days 3650)

# Trigger 2: Also run upon user logon
$TriggerLogon = New-ScheduledTaskTrigger -AtLogon

# Settings: Ensure execution on missed schedules and on battery power
$Settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries

Register-ScheduledTask `
    -TaskName $TaskName `
    -Action $Action `
    -Trigger @($TriggerRepeat, $TriggerLogon) `
    -Settings $Settings `
    -User $env:USERNAME `
    -Description "Fetches Polisen API events every $IntervalHours hours with automated deduplication." `
    -Force

Write-Host "Scheduled task '$TaskName' registered successfully!"
