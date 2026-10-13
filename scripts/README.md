# Automation & Pipeline Runner (`scripts/`)

## 1. Overview & Purpose
This module holds the headless pipeline runner and the Windows Task Scheduler setup scripts that drive the daily lifecycle.

There is no resident orchestrator (no Airflow, no Dagster daemon). The OS scheduler starts one Python process, the process does its work and exits, and idle cost is zero.

> **Decision:** A custom lightweight runner was chosen over Dagster for this project's scale. Steps are written so they can be wrapped as Dagster assets later if a lineage UI is wanted. dbt and MLflow stay separate tools; the runner only calls them.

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

| Script | What it actually does |
| :--- | :--- |
| `schedule_polisen_fetcher.ps1` | Registers task `PolisenDataFetcher`: runs `python ingestion/polisen_fetcher.py` daily at 10:00 using Windows Python. |
| `setup_task.ps1` | Registers task `Polisen Ingestion Daemon`: runs the Polisen fetcher every 2 hours via WSL, plus at logon, with `StartWhenAvailable`. |
| `schedule_smhi_forecast.ps1` | Registers task `SMHIForecastFetcher`: runs `python ingestion/smhi_forecast_fetcher.py` every 3 hours (and on logon) with `StartWhenAvailable` to archive every SMHI NWP model run without duplicates. |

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
