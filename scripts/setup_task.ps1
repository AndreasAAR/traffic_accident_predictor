$TaskName = "Polisen Ingestion Daemon"
$TaskPath = "\"
$ActionScript = "wsl.exe"
$ActionArg = "-e python3 /mnt/c/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/polisen_fetcher.py"

Write-Host "Configuring Task '$TaskName' to survive restarts..."

$Action = New-ScheduledTaskAction -Execute $ActionScript -Argument $ActionArg

# 1. Trigger to repeat every 2 hours
$TriggerOnce = New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Hours 2) -RepetitionDuration (New-TimeSpan -Days 3650)

# 2. Trigger to fire immediately when you log in (survives restart)
$TriggerLogon = New-ScheduledTaskTrigger -AtLogon

# Settings to ensure it runs even if it missed a schedule, and allows running on laptop battery
$Settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries

# Register the task, overwriting if it exists (-Force)
Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger @($TriggerOnce, $TriggerLogon) -Settings $Settings -Description "Fetches Polisen API data every 2 hours via WSL" -Force

Write-Host "Task '$TaskName' has been created and configured to survive restarts!"
