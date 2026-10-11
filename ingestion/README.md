# Ingestion Daemon

## Purpose
This directory contains lightweight Python daemons responsible for fetching raw data from external APIs (such as Polisen Events and SMHI Meteorological forecasts) and landing raw JSON snapshots into MinIO.

## Execution
These daemons are designed to run independently as background tasks, separate from heavy containerized workloads.

## Constraints
* Idempotency: All ingestion scripts must deduplicate records (e.g., incident IDs) so that backfilling or re-running does not corrupt downstream data.
* Isolation: Logic should be testable without live MinIO or external APIs (using `pytest` and mocks).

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
