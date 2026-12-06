# Ingestion Daemon

## Purpose
This directory contains lightweight Python fetchers responsible for pulling raw data from external APIs (Polisen Events, SMHI forecasts and observations, SCB, Trafikanalys, Viltolyckor) and landing it in the local `data/<source>/` partitions.

## Module Documentation Hub
* [`ingestion/mission.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/mission.md) — Scope, objectives, and lake intake boundaries.
* [`ingestion/ARCHITECTURE.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/ARCHITECTURE.md) — Fetcher data flow, deduplication, and SQLite audit layer.
* [`ingestion/CODEMAP.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/CODEMAP.md) — Catalog of fetcher scripts, registry functions, and test mappings.
* [`ingestion/DECISIONS.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/DECISIONS.md) — Architectural decisions (headless execution, `snow1g` gzip, SQLite logger).
* [`ingestion/roadmap.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/roadmap.md) — Completed milestones and active data feed integrations.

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

### Deduplication & Idempotency Guarantee
The Polisen ingestion pipeline enforces a multi-tiered deduplication strategy:
1. **API Event Ingestion Layer ([`polisen_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/polisen_fetcher.py)):**
   * Normalizes all event IDs (`int(raw_id)`) upon reading monthly lake files and receiving incoming API responses.
   * Compares incoming events against the local index in memory; already-stored events are dropped before disk serialization.
   * Serializes back sorted descending by datetime, guaranteeing deterministic file structures.
2. **Editorial Article Extraction Layer ([`polisen_article_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/polisen_article_fetcher.py)):**
   * Automatically triggered on all incoming events.
   * Indexes existing article partitions by integer `parent_event_id`.
   * **Strict zero-redundancy network policy:** If an event article is already stored in `polisen_articles_YYYY_MM.json`, the fetcher immediately skips it without making an outbound HTTP request.
   * Unbundles multi-incident regional summaries (*Sammanfattning*) and extracts acute accident signals (`has_traffic_incident`, `has_injury`, `has_road_blockage`, `mentions_weather`, `viltolyckor_mentioned`, `extracted_roads`) plus normalized English snake_case **vehicle & road-user types** (`vehicle_types`: `passenger_car`, `heavy_truck`, `bus`, `motorcycle_moped`, `tractor_work_vehicle`, `bicycle_scooter`, `pedestrian`, `rail`; `has_heavy_vehicle`, `has_vulnerable_road_user`, `is_multi_vehicle_type`) with place-name false-positive guards (`busshållplats`, `busstorget`, `cykelbana`, `övergångsställe`).
   * Provides `enrich_cached_articles()` for offline, zero-HTTP idempotent backfill of existing monthly JSON partitions.
3. **dbt SQL Transformation Layer (`stg_polisen_events.sql` & `stg_polisen_articles.sql`):**
   * Applies `QUALIFY ROW_NUMBER() OVER (PARTITION BY event_id ORDER BY event_timestamp DESC) = 1` inside DuckDB views, providing defense-in-depth against cross-partition duplicates or manual file drops.

