# PowerShell script to stop and unregister local Windows Scheduled Tasks
# Replaces local Windows Task Scheduler daemons with GitHub Actions workflows
# (.github/workflows/polisen_fetcher.yml and .github/workflows/smhi_forecast_fetcher.yml)

$TaskNames = @(
    "PolisenDataFetcher",
    "SMHIForecastFetcher",
    "Polisen Ingestion Daemon"
)

foreach ($TaskName in $TaskNames) {
    $Task = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    if ($Task) {
        Write-Host "Stopping scheduled task '$TaskName' (current state: $($Task.State))..."
        Stop-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
        Write-Host "Unregistering scheduled task '$TaskName'..."
        Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
        Write-Host "Successfully removed '$TaskName'."
    } else {
        Write-Host "Scheduled task '$TaskName' is not registered (already removed)."
    }
}

# Terminate any currently running background fetcher processes started by Task Scheduler
$RunningProcs = Get-CimInstance Win32_Process -Filter "Name LIKE 'python%'" -ErrorAction SilentlyContinue |
    Where-Object { $_.CommandLine -match "polisen_fetcher\.py|smhi_forecast_fetcher\.py" }

foreach ($Proc in $RunningProcs) {
    Write-Host "Stopping running background process PID $($Proc.ProcessId): $($Proc.CommandLine)"
    Stop-Process -Id $Proc.ProcessId -Force -ErrorAction SilentlyContinue
}

Write-Host "All local ingestion scheduled tasks have been stopped and unregistered."
