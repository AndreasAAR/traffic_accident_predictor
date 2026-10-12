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
| `setup_task.ps1` | Registers task `Polisen Ingestion Daemon`: runs the same fetcher every 2 hours via WSL, plus at logon, with `StartWhenAvailable`. |

> **Note:** These two scripts overlap. Polisen only exposes a sliding window of about 500 events, so the 2-hour schedule is the safer one. Pick one and unregister the other to avoid duplicate runs. Both are safe, because the fetcher deduplicates by event ID. When `run_daily_pipeline.py` exists, both should be replaced by a single task that calls it.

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
