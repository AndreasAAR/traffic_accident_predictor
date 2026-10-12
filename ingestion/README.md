# Ingestion Daemon

## Purpose
This directory contains lightweight Python fetchers responsible for pulling raw data from external APIs (Polisen Events, SMHI forecasts and observations, SCB, Trafikanalys, Viltolyckor) and landing it in the local `data/<source>/` partitions.

## Execution
These fetchers run as short headless processes started by Windows Task Scheduler (see `scripts/README.md`), not as resident services. Every fetch is logged to `data/ingestion_metadata.db` via `db_logger.py`.

## Constraints
* Idempotency: All ingestion scripts must deduplicate records (e.g., incident IDs) so that backfilling or re-running does not corrupt downstream data.
* Isolation: Logic should be testable without external APIs (using `pytest` and mocks).

## Scheduling via Windows Task Scheduler (WSL)

To ensure continuous data capture without running heavy Docker containers 24/7, you can schedule the `polisen_fetcher.py` daemon directly via Windows Task Scheduler using WSL.

Since the Polisen API only exposes a sliding window of the latest ~500 events, it is crucial to run the fetcher periodically.

### Setup Instructions

1. Open **Task Scheduler** in Windows.
2. Click **Create Task...**
3. Under the **General** tab, name the task (e.g., `Polisen Ingestion Daemon`) and select "Run whether user is logged on or not".
4. Under the **Triggers** tab, create a new trigger:
   - Begin the task: "On a schedule"
   - Check **Repeat task every:** and set it to **2 hours** (or an interval suitable to capture the ~500 event window).
   - Set the duration to **Indefinitely**.
5. Under the **Actions** tab, create a new action:
   - Action: "Start a program"
   - Program/script: `wsl.exe`
   - Add arguments: `-e python3 /mnt/c/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/polisen_fetcher.py`
   *(Adjust the path if your repository is located elsewhere.)*

### Deduplication Guarantee
The `polisen_fetcher.py` script enforces strict idempotency. By storing and evaluating the unique incident IDs, you can safely schedule this task to run as frequently as needed; the local JSON/Parquet storage will only append newly discovered unique events.
