# Automation & Orchestration Subsystem Architectural Decisions (`scripts/`)

## ADR-SCR-001: Native OS Task Scheduler over Resident Orchestration Daemons
* **Status:** Accepted
* **Context:** Orchestrating multi-step pipelines is frequently delegated to heavy tools like Apache Airflow, Dagster daemon, or Prefect Server, requiring constant background containers.
* **Decision:** Utilize Windows Task Scheduler (and cron on Linux/WSL) to trigger single-run Python orchestration processes.
* **Rationale:** A personal developer workstation or edge deployment cannot afford 4–8 GB idle RAM usage. The native OS scheduler consumes 0 MB RAM when idle.

---

## ADR-SCR-002: Catch-Up Strategy with Selective Forecast Skipping
* **Status:** Accepted
* **Context:** When the machine is shut down or asleep over a weekend, scheduled runs are missed.
* **Decision:** On startup, the runner detects missing dates from `fetch_logs`. It catches up ground-truth incident records and historical evaluations sequentially, but skips forecast backfill (as SMHI `snow1g` only serves the current forecast).
* **Rationale:** Accurately repairs historical ground-truth datasets without making futile calls for non-existent past forecast states.

---

## ADR-SCR-003: Single Daily Pipeline Runner (`run_daily_pipeline.py`)
* **Status:** Accepted
* **Context:** Running each subsystem independently via separate uncoordinated cron jobs risks race conditions (e.g., dbt running before ingestion completes, or inference running before dbt finishes).
* **Decision:** Unify daily pipeline execution into a single sequenced Python script with fail-fast exit codes and step dependencies.
* **Rationale:** Guarantees strict ordering, consolidated logging to `data/ingestion_metadata.db`, and straightforward local debugging.

---

## ADR-SCR-004: Migrating Recurring Ingestion from Local Task Scheduler to GitHub Actions
* **Status:** Accepted
* **Context:** Local Windows Scheduled Tasks (`PolisenDataFetcher`, `SMHIForecastFetcher`) stopped collecting snapshots whenever the host machine was powered down, creating gaps in non-backfillable feeds (`polisen_events` sliding window and `smhi_forecast` `snow1g`).
* **Decision:** Unregister local Windows Scheduled Tasks via `scripts/unregister_local_tasks.ps1` and transfer the 2-hour Polisen and 3-hour SMHI forecast schedules to `.github/workflows/polisen_fetcher.yml` and `.github/workflows/smhi_forecast_fetcher.yml` using a shared concurrency group (`lakehouse-data-ingestion`).
* **Rationale:** Ensures continuous 24/7 ingestion without local machine uptime requirements while preventing git push/SQLite conflicts across overlapping schedules.

