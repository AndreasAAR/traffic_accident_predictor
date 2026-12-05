# Automation & Pipeline Runner (`scripts/`)

## 1. Overview & Purpose
This module holds the headless pipeline runner and the Windows Task Scheduler setup scripts that drive the daily lifecycle.

There is no resident orchestrator (no Airflow, no Dagster daemon). The OS scheduler starts one Python process, the process does its work and exits, and idle cost is zero.

> **Decision:** A custom lightweight runner was chosen over Dagster for this project's scale. Steps are written so they can be wrapped as Dagster assets later if a lineage UI is wanted. dbt and MLflow stay separate tools; the runner only calls them.

## Module Documentation Hub
* [`scripts/mission.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/scripts/mission.md) — Scope, automation mission, and zero-idle objectives.
* [`scripts/ARCHITECTURE.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/scripts/ARCHITECTURE.md) — Pipeline execution sequence, catch-up logic, and PowerShell setup.
* [`scripts/CODEMAP.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/scripts/CODEMAP.md) — Inventory of PowerShell scripts and Python runners.
* [`scripts/DECISIONS.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/scripts/DECISIONS.md) — Architectural decisions (OS Task Scheduler, catch-up strategies).
* [`scripts/roadmap.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/scripts/roadmap.md) — Completed task scripts and pipeline runner milestones.

---

## 2. Runner Design (`run_daily_pipeline.py`, planned)

```
Task Scheduler (06:00, StartWhenAvailable)
        │
        ▼
run_daily_pipeline.py
  1. Determine which days are missing (compare today with last success in ingestion_metadata.db)
  2. For each missing day, in order:
       fetch_smhi_forecast  ─►  fetch_polisen (idempotent)  ─►  dbt run + dbt test
         ─►  train_if_needed  ─►  batch_inference  ─►  evaluate_yesterday
  3. Log every step (status, rows, duration, error) to ingestion_metadata.db
```

### Rules every step must follow
* **Idempotent:** re-running a step for the same day must not change results or duplicate rows.
* **Skip-if-fresh:** check `fetch_logs` first. If the source was fetched within its documented update window (see each `data/<source>/metadata.md`), skip it.
* **Declared inputs and outputs:** each step is a plain function with its upstream dependencies listed, which keeps a later Dagster migration cheap.
* **Retries:** transient network errors retry with backoff (3 attempts). A failed step marks the run as failed and stops downstream steps; it never silently continues.
* **Catch-up:** if the PC was off or asleep, the next run backfills missed days in order. Forecast data cannot be backfilled (SMHI only serves the current forecast), so only the ground-truth evaluation and Polisen/NVR deltas are caught up.
* **No secrets in code:** read credentials from environment variables.

---

## 3. Existing Scripts
## 3. GitHub Actions Workflows & Local Scripts

| Script | What it actually does |
Recurring ingestion has been transferred from local Windows Task Scheduler tasks to GitHub Actions workflows (`.github/workflows/`) so snapshots are collected 24/7 even when the local workstation is powered off:

| Workflow / Script | What it does |
| :--- | :--- |
| `schedule_polisen_fetcher.ps1` | Registers task `PolisenDataFetcher`: runs `python ingestion/polisen_fetcher.py` daily at 10:00 using Windows Python. |
| `setup_task.ps1` | Registers task `Polisen Ingestion Daemon`: runs the Polisen fetcher every 2 hours via WSL, plus at logon, with `StartWhenAvailable`. |
| `schedule_smhi_forecast.ps1` | Registers task `SMHIForecastFetcher`: runs `python ingestion/smhi_forecast_fetcher.py` every 3 hours (and on logon) with `StartWhenAvailable` to archive every SMHI NWP model run without duplicates. |
| [`.github/workflows/polisen_fetcher.yml`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/.github/workflows/polisen_fetcher.yml) | Runs `python ingestion/polisen_fetcher.py` every 2 hours (`0 */2 * * *`) and commits updated `data/polisen/` & `data/ingestion_metadata.db`. |
| [`.github/workflows/smhi_forecast_fetcher.yml`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/.github/workflows/smhi_forecast_fetcher.yml) | Runs `python ingestion/smhi_forecast_fetcher.py` every 3 hours (`0 */3 * * *`) and commits new `data/smhi/forecasts/` snapshots & `data/ingestion_metadata.db`. |
| [`unregister_local_tasks.ps1`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/scripts/unregister_local_tasks.ps1) | Stops and unregisters all local Windows Task Scheduler tasks (`PolisenDataFetcher`, `SMHIForecastFetcher`, `Polisen Ingestion Daemon`). |
| `schedule_polisen_fetcher.ps1` | (Legacy local) Registers task `PolisenDataFetcher` in Windows Task Scheduler every 2 hours. |
| `setup_task.ps1` | (Legacy local) Registers task `Polisen Ingestion Daemon` every 2 hours via WSL. |
| `schedule_smhi_forecast.ps1` | (Legacy local) Registers task `SMHIForecastFetcher` in Windows Task Scheduler every 3 hours. |

> **Note on Polisen tasks:** `setup_task.ps1` and `schedule_polisen_fetcher.ps1` overlap. Because the Polisen API only exposes a ~500 event sliding window, the 2-hour schedule (`setup_task.ps1`) is the recommended one.

### Metadata & Freshness Engine
Scripts and pipeline runners do not guess update schedules or re-read Markdown. Each dataset directory contains a machine-readable `metadata.json` declaring:
* `freshness.min_interval_hours` & `freshness.max_age_hours`
* `schedule.interval_hours` & `schedule.cron`
* `backfill.possible` & `backfill.window`

Use `python -m ingestion.source_registry` to inspect the live status of all sources.

---

## 4. Task Scheduler Commands

```powershell
# Register (PowerShell, from the repo root)
powershell -ExecutionPolicy Bypass -File scripts/setup_task.ps1

# Inspect
Get-ScheduledTask -TaskName "*Polisen*"
Get-ScheduledTaskInfo -TaskName "PolisenDataFetcher"

# Remove the overlapping daily task
Unregister-ScheduledTask -TaskName "PolisenDataFetcher" -Confirm:$false
```

Required task settings for a laptop: `StartWhenAvailable`, `AllowStartIfOnBatteries`, `DontStopIfGoingOnBatteries`.

---

## 5. Planned Scripts

| Script | Purpose |
| :--- | :--- |
| `run_daily_pipeline.py` | The runner described above. |
| `run_ground_truth_eval.py` | Compare yesterday's predictions with actual Polisen incidents, log metrics to MLflow, check drift. May become a step inside the runner instead of a separate script. |

Per the project's TDD policy, each step gets a failing `pytest` test (with mocked APIs) before its implementation.
