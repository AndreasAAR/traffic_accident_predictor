# Automation & Orchestration Subsystem Architecture (`scripts/`)

## 1. Pipeline Execution Flow

The daily orchestration lifecycle is triggered by native OS scheduling at 06:00 (with `StartWhenAvailable` to guarantee execution upon laptop boot):

```
OS Task Scheduler (Daily 06:00 / StartWhenAvailable)
                          │
                          ▼
               scripts/run_daily_pipeline.py
                          │
        ┌─────────────────┼─────────────────┐
        ▼                 ▼                 ▼
 1. Check Missing   2. Sequential DAG  3. Audit Log
    Days in SQLite     Execution          to SQLite
        │                 │
        │                 ├── 2a. Fetch SMHI 10-day forecasts (snow1g)
        │                 ├── 2b. Ingest Polisen events (idempotent sliding window)
        │                 ├── 2c. Execute dbt run & dbt test in DuckDB
        │                 ├── 2d. Run 10-day batch model inference (inference.py)
        │                 └── 2e. Evaluate yesterday's predictions against actuals
        │
        ▼
 Exit (0 MB idle RAM)
```

---

## 2. Resilience & Execution Principles

* **Idempotency:** Re-running any pipeline step for the same date must produce identical results without duplicating lake records.
* **Skip-If-Fresh:** Scripts inspect `fetch_logs` in `data/ingestion_metadata.db` against `metadata.json` freshness contracts to avoid redundant network calls.
* **Catch-Up Logic:** If the system missed days due to machine downtime, the runner catches up missed ground-truth evaluations and historical police dispatches in order. (Note: SMHI forecasts only serve current time, so forecast backfill is skipped).
* **Linear Retries:** Transient network timeouts retry up to 3 times with exponential backoff before failing the task.

---

## 3. PowerShell Task Automation

PowerShell deployment scripts register Windows tasks with essential laptop settings:
* `StartWhenAvailable`: Runs task at first opportunity if missed while off/asleep.
* `AllowStartIfOnBatteries`: Ensures runs occur even on battery power.
* `DontStopIfGoingOnBatteries`: Prevents mid-execution interruption when unplugging charger.
