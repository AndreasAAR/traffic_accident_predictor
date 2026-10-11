$action = New-ScheduledTaskAction -Execute "python" -Argument "c:\Projects\Personal\weather_traffic_incident_prediction_sweden\ingestion\polisen_fetcher.py" -WorkingDirectory "c:\Projects\Personal\weather_traffic_incident_prediction_sweden"
$trigger = New-ScheduledTaskTrigger -Daily -At 10:00AM
Register-ScheduledTask -Action $action -Trigger $trigger -TaskName "PolisenDataFetcher" -Description "Daily fetch of Polisen traffic events" -User $env:USERNAME
Write-Host "Scheduled task 'PolisenDataFetcher' created successfully. It will run daily at 10:00 AM."
