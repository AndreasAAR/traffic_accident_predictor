# Repository Code Map & Navigation Index

## 1. Directory Overview & Module Roles

```
weather_traffic_incident_prediction_sweden/
├── specs/               # High-level architecture, roadmap, codemap, ADRs, and guidelines
├── data/                # Lakehouse storage (partitioned Parquet/JSON) & ingestion_metadata.db
│   ├── polisen/         # Polisen sliding window snapshots + metadata.json / metadata.md
│   ├── smhi_forecast/   # Timestamped gzip NWP forecasts + metadata.json / metadata.md
│   ├── scb/             # Population demographics by county + metadata.json / metadata.md
│   ├── trafikanalys/    # Vehicle exposure statistics + metadata.json / metadata.md
│   ├── viltolyckor/     # Historical wildlife accident records + metadata.json / metadata.md
│   └── raw_manual/      # Manual CSV/Excel drop directory for STRADA reports
├── ingestion/           # Headless Python data fetchers & source metadata registry
├── dbt_project/         # dbt-duckdb transformation project (staging, intermediate, marts)
├── models/              # LightGBM Poisson models, feature store assembly, SHAP sentinels
├── mlops/               # MLflow SQLite registry, Pydantic schemas, Evidently drift tracking
├── scripts/             # Daily pipeline runner and OS Task Scheduler deployment scripts
├── visualization/       # Streamlit 10-day risk dashboard & Folium static HTML exporter
└── tests/               # Pytest suite with isolated test DB fixtures & SQLite audit reporter
```

---

## 2. Key Files, Functions, and Symbols

### Ingestion Subsystem (`ingestion/`)
*Scoped documentation:* [`ingestion/README.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/README.md)
* [`ingestion/polisen_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/polisen_fetcher.py):
  * `fetch_polisen_events(limit)`: Polls live Polisen REST API for incident dispatches.
  * `deduplicate_events(new_events, existing_events)`: Strict ID deduplication preventing duplicate rows.
  * `save_events(events, output_path)`: Writes partitioned JSON/Parquet snapshots.
* [`ingestion/smhi_forecast_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/smhi_forecast_fetcher.py):
  * `fetch_point_forecast(lat, lon)`: Fetches 10-day NWP point forecasts via `snow1g` endpoint v1.
  * `is_forecast_unchanged(new_payload, last_file)`: MD5/content hash comparison to skip redundant snapshots.
  * `save_forecast_snapshot(payload, county_id, run_time)`: Compresses snapshots to timestamped `.json.gz`.
* [`ingestion/source_registry.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/source_registry.py):
  * `SourceMetadata`: Pydantic dataclass validating `metadata.json` schedules, SLAs, and backfill rules.
  * `DataSourceRegistry`: Queries all registered datasets, checks freshness against `ingestion_metadata.db`.
* [`ingestion/db_logger.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/db_logger.py):
  * `DatabaseLogger`: Manages SQLite operations for `fetch_logs` and `source_configs`.
  * `log_fetch_operation(source, status, records, error)`: Records audit entry with execution timing.
* [`ingestion/historical_accidents_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/historical_accidents_fetcher.py):
  * Ingests historical police accident logs with backfill and schema translation.
* [`ingestion/scb_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/scb_fetcher.py):
  * Ingests regional population counts for per-capita normalization.
* [`ingestion/viltolyckor_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/viltolyckor_fetcher.py) & [`ingestion/trafikanalys_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/trafikanalys_fetcher.py):
  * Ingests historical wildlife collision records and active vehicle fleet counts.

### Database & Audit Layer (`data/ingestion_metadata.db`)
* `fetch_logs`: Schema `(id, source_name, fetch_timestamp, status, records_fetched, error_message, duration_sec)`.
* `test_runs`: Schema `(id, timestamp, duration_sec, total_tests, passed, failed, skipped, error_count, failed_node_ids)`.
* `source_configs`: Schema `(source_name, interval_hours, max_age_hours, last_updated)`.

### Tests Subsystem (`tests/`)
* [`tests/conftest.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/conftest.py):
  * `isolated_metadata_db`: Pytest fixture injecting temporary SQLite database per test.
  * `pytest_sessionfinish`: Hook recording test suite execution metrics directly into `test_runs`.
* [`tests/log_reporter.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/log_reporter.py):
  * CLI tool (`python -m tests.log_reporter`) displaying historical test runs and regression nodes.

### Planned Modules & Components
* **`scripts/run_daily_pipeline.py`** ([`scripts/README.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/scripts/README.md)):
  * Central task runner coordinating missing-day catch-up, ingestion, dbt models, inference, and drift evaluation.
* **`models/feature_store.py` & `models/train_predictor.py`** ([`models/README.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/models/README.md)):
  * Feature matrix construction at the 21 County Centroids, LightGBM Poisson model fitting, MLflow logging.
* **`models/leakage_sentinel.py`** ([`models/README.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/models/README.md)):
  * SHAP-based feature attribution gate enforcing the $<65\%$ contribution ceiling.
* **`visualization/app.py` & `export_static_map.py`** ([`visualization/README.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/visualization/README.md)):
  * Interactive Streamlit map dashboard and static Folium HTML export for GitHub Pages.

---

## 3. Implementation to Test Mapping

Every implementation file is matched with dedicated fast-running unit tests:

| Source File | Test File | Test Focus & Verification |
| :--- | :--- | :--- |
| [`ingestion/polisen_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/polisen_fetcher.py) | [`tests/test_polisen_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/test_polisen_fetcher.py) | API parsing, sliding window deduplication, Parquet output. |
| [`ingestion/smhi_forecast_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/smhi_forecast_fetcher.py) | [`tests/test_smhi_forecast_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/test_smhi_forecast_fetcher.py) | `snow1g` v1 parameter parsing, gzip hashing, unchanged skip logic. |
| [`ingestion/source_registry.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/source_registry.py) | [`tests/test_source_registry.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/test_source_registry.py) | Schema validation, freshness checks, missing file handling. |
| [`ingestion/scb_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/scb_fetcher.py) | [`tests/test_scb_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/test_scb_fetcher.py) | SCB PxWebApi payload parsing, county code normalization. |
| [`ingestion/historical_accidents_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/historical_accidents_fetcher.py) | [`tests/test_historical_accidents_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/test_historical_accidents_fetcher.py) | Historical log parsing and batch extraction. |
| [`ingestion/db_logger.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/db_logger.py) | [`tests/test_historical_accidents_logging.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/test_historical_accidents_logging.py) | SQLite transaction integrity, duration recording, schema creation. |
| [`tests/conftest.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/conftest.py) | Automatic verification | Audits every pytest session finish to `data/ingestion_metadata.db`. |

---

## 4. Extension Navigation: Where to Add Code

* **New Data Feed:** Implement in `ingestion/<source>_fetcher.py`, add `data/<source>/metadata.json`, register in `ingestion/source_registry.py`, add `tests/test_<source>_fetcher.py`.
* **New SQL Transformation:** Add `.sql` model under `dbt_project/models/staging/`, `intermediate/`, or `marts/`. Declare model contracts in `schema.yml`.
* **New Machine Learning Model:** Implement in `models/`, add hyperparameter search in `models/train_predictor.py`, author unit tests in `tests/test_models.py`.
* **New Pipeline Task / Step:** Add step function to `scripts/run_daily_pipeline.py`, write mock unit test in `tests/test_pipeline_runner.py`.
* **New UI Widget or Map Layer:** Add component in `visualization/app.py` or export script in `visualization/export_static_map.py`.
