# Automation & Pipeline Runners (`scripts/`)

## 1. Overview & Purpose
This module contains the headless automation scripts, Windows Task Scheduler setup recipes, and daily batch runner scripts that drive the continuous lakehouse lifecycle.

Because the system runs locally without 24/7 Docker/Airflow containers, tasks are scheduled natively by the OS to execute quickly, log metadata to SQLite, and exit.

---

## 2. Execution Scripts

| Script | Purpose & Frequency |
| :--- | :--- |
| `run_daily_pipeline.py` | Master orchestrator executed daily at 06:00. Runs SMHI forecast fetch $\to$ dbt models $\to$ Model inference $\to$ Map update. |
| `run_ground_truth_eval.py` | Evaluator executed daily at 06:30. Ingests yesterday's actual Polisen incidents, calculates realized error, logs to MLflow, and checks drift. |
| `schedule_polisen_fetcher.ps1` | PowerShell configuration script registering the Polisen daily fetcher in Windows Task Scheduler. |
| `setup_task.ps1` | Utility script to inspect or reconfigure Windows scheduled jobs. |

---

## 3. Windows Task Scheduler Setup

To register the automated daily jobs on Windows:

```powershell
# Run PowerShell as Administrator:
powershell -ExecutionPolicy Bypass -File scripts/schedule_polisen_fetcher.ps1
```

To verify currently registered tasks:
```powershell
Get-ScheduledTask -TaskName "*Polisen*"
```
