# Ingestion Subsystem Architecture (`ingestion/`)

## 1. Architectural Blueprint & Data Flow

The Ingestion subsystem acts as the intake manifold of the lakehouse, polling external endpoints and landing raw immutable snapshots into `data/`.

```
External APIs (Polisen, SMHI, SCB, Trafa, NVR)
                       │
                       ▼
         ┌───────────────────────────┐
         │  Ingestion Python CLI     │
         │  (Triggered by Task Sched)│
         └─────────────┬─────────────┘
                       │
        ┌──────────────┴──────────────┐
        ▼                             ▼
┌───────────────┐             ┌───────────────┐
│ Raw Partition │             │ SQLite Audit  │
│ `data/<src>/` │             │ `fetch_logs`  │
│ (.json.gz)    │             │ (Duration/N)  │
└───────────────┘             └───────────────┘
```

---

## 2. Component Structure

1. **API Fetchers (`*_fetcher.py`):**
   * [`polisen_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/polisen_fetcher.py): Polls live police dispatches, deduplicates incident IDs, and writes partitioned JSON/Parquet snapshots.
   * [`smhi_forecast_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/smhi_forecast_fetcher.py): Queries the active `snow1g` v1 endpoint for Sweden's 21 County Centroids and archives gzipped snapshots.
   * [`scb_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/scb_fetcher.py): Pulls county population counts via SCB REST API.
   * [`trafikanalys_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/trafikanalys_fetcher.py): Fetches county registered passenger car fleets for exposure offsets.
   * [`viltolyckor_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/viltolyckor_fetcher.py): Ingests wildlife collision incident records from NVR.
   * [`historical_accidents_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/historical_accidents_fetcher.py): Ingests historical police accident archives with backfill support.

2. **Source Registry & Contract Layer:**
   * [`source_registry.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/source_registry.py): Parses each `data/<source>/metadata.json` contract to validate update intervals, SLAs, and backfill rules.

3. **Telemetry & Audit Layer:**
   * [`db_logger.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/db_logger.py): Thread-safe SQLite logger that writes fetch metrics into `data/ingestion_metadata.db`.

---

## 3. Data Integrity & Anti-Corruption Mechanisms

* **Content Hashing:** SMHI NWP forecasts use MD5 hashing (`is_forecast_unchanged`) to skip redundant snapshots when meteorological models have not updated.
* **ID Deduplication:** The Polisen fetcher compares incoming event IDs against existing lake records to prevent row duplication across sliding 500-event windows.
* **Storage Compression:** High-frequency forecast snapshots are stored in `.json.gz` format, cutting raw JSON storage volume by $>85\%$.
