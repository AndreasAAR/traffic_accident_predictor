# Automation & Orchestration Subsystem Code Map (`scripts/`)

## 1. Script & Tool Catalog

| File Path | Role | Description |
| :--- | :--- | :--- |
| [`setup_task.ps1`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/scripts/setup_task.ps1) | PowerShell Task Setup | Registers 2-hour repeating Task Scheduler daemon for Polisen fetcher via WSL with `StartWhenAvailable`. |
| [`schedule_smhi_forecast.ps1`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/scripts/schedule_smhi_forecast.ps1) | PowerShell Task Setup | Registers 3-hour repeating task to archive fresh SMHI NWP runs without duplicates. |
| [`schedule_polisen_fetcher.ps1`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/scripts/schedule_polisen_fetcher.ps1) | PowerShell Task Setup | Daily Windows Python registration (overlapping with `setup_task.ps1`). |
| [`.github/workflows/polisen_fetcher.yml`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/.github/workflows/polisen_fetcher.yml) | GitHub Actions Workflow | Runs `ingestion/polisen_fetcher.py` every 2 hours (`0 */2 * * *`) with serialized git commit/push. |
| [`.github/workflows/smhi_forecast_fetcher.yml`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/.github/workflows/smhi_forecast_fetcher.yml) | GitHub Actions Workflow | Runs `ingestion/smhi_forecast_fetcher.py` every 3 hours (`0 */3 * * *`) with serialized git commit/push. |
| [`unregister_local_tasks.ps1`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/scripts/unregister_local_tasks.ps1) | PowerShell Task Cleanup | Stops and unregisters local `PolisenDataFetcher`, `SMHIForecastFetcher`, and `Polisen Ingestion Daemon` tasks. |
| [`setup_task.ps1`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/scripts/setup_task.ps1) | Legacy PowerShell Setup | Registers 2-hour repeating Task Scheduler daemon for Polisen fetcher via WSL with `StartWhenAvailable`. |
| [`schedule_smhi_forecast.ps1`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/scripts/schedule_smhi_forecast.ps1) | Legacy PowerShell Setup | Registers 3-hour repeating task to archive fresh SMHI NWP runs without duplicates. |
| [`schedule_polisen_fetcher.ps1`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/scripts/schedule_polisen_fetcher.ps1) | Legacy PowerShell Setup | Local Windows Python Task Scheduler registration. |
| `run_daily_pipeline.py` | Orchestration Runner | Planned end-to-end master runner executing Ingestion -> dbt -> Inference -> Ground Truth Evaluation. |
| `run_ground_truth_eval.py`| Performance Evaluator | Compares yesterday's county predictions against actual Polisen dispatches, logging drift to MLflow. |

---

## 2. Common PowerShell Management Commands

```powershell
# Register the 2-hour Polisen daemon
powershell -ExecutionPolicy Bypass -File scripts/setup_task.ps1

# Register the 3-hour SMHI forecast snapshot daemon
powershell -ExecutionPolicy Bypass -File scripts/schedule_smhi_forecast.ps1

# Inspect registered tasks
Get-ScheduledTask -TaskName "*Polisen*"
Get-ScheduledTask -TaskName "*SMHI*"

# View last run result
Get-ScheduledTaskInfo -TaskName "Polisen Ingestion Daemon"
```
