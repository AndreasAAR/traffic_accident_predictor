# Repository Code Map & Navigation Index

## 1. Directory Overview & Module Roles

```
weather_traffic_incident_prediction_sweden/
├── .github/workflows/   # GitHub Actions ingestion, daily pipeline, and CI workflows
├── specs/               # Architecture, roadmap, codemap, ADRs, guidelines, and 14-evening portfolio plan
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
├── scripts/             # Daily pipeline runner and local task unregister/setup scripts
├── visualization/       # Streamlit 10-day risk dashboard & static Leaflet Executive Showcase exporter
├── docs/                # Standalone GitHub Pages pre-rendered showcase, manifest.json, and PORTFOLIO_INTEGRATION.md
└── tests/               # Pytest suite with isolated test DB fixtures & SQLite audit reporter
```

---

## 2. Key Files, Functions, and Symbols

### Ingestion Subsystem (`ingestion/`)
*Scoped documentation:* [`ingestion/README.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/README.md)
* [`ingestion/polisen_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/polisen_fetcher.py):
  * `fetch_polisen_events(limit)`: Polls live Polisen REST API for incident dispatches and triggers full article extraction.
  * `deduplicate_events(new_events, existing_events)`: Strict ID deduplication preventing duplicate rows.
  * `save_events(events, output_path)`: Writes partitioned JSON/Parquet snapshots.
* [`ingestion/polisen_article_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/polisen_article_fetcher.py):
  * `extract_vehicle_signals(text)`: Extracts normalized English snake_case `vehicle_types` (`passenger_car`, `heavy_truck`, `bus`, `motorcycle_moped`, `tractor_work_vehicle`, `bicycle_scooter`, `pedestrian`, `rail`), `has_heavy_vehicle`, `has_vulnerable_road_user`, and `is_multi_vehicle_type` with place-name false-positive guards.
  * `extract_article_payload(html_content)`: Parses Polisen editorial HTML for traffic, injury, road blockage, weather, wildlife, highway, and vehicle-type signals.
  * `fetch_and_save_articles(events, output_dir)`: Idempotently scrapes and stores new articles with combined summary+article vehicle-type extraction.
  * `enrich_cached_articles(data_dir)`: Offline, zero-HTTP idempotent enrichment of cached `polisen_articles_*.json` partitions.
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
* [`ingestion/scb_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/scb_fetcher.py) & [`ingestion/scb_guest_nights_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/scb_guest_nights_fetcher.py):
  * Ingests regional population counts and SCB PxWebApi (`NV1701T5BM`) monthly county guest nights / tourism seasonality (with optional 2025+ `data/raw_manual/` Tillväxtverket CSV override).
* [`ingestion/viltolyckor_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/viltolyckor_fetcher.py) & [`ingestion/trafikanalys_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/trafikanalys_fetcher.py):
  * Ingests historical wildlife collision records and active vehicle fleet / driven mileage statistics.
* [`ingestion/trafikverket_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/trafikverket_fetcher.py) & [`ingestion/trafikverket_bransch_scraper.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/trafikverket_bransch_scraper.py):
  * `fetch_and_save_trafikverket()`: Queries Trafikverket Open API (`WeatherMeasurepoint` v2.1, `RoadCondition` v1.2, `Situation` v1.6 `Vägarbete`/`Hinder`) and writes compact 21-county hourly snapshots to `data/trafikverket/`.
  * `fetch_and_save_territorial_vkt()`: Scrapes Trafikverket Bransch annual state-road VKT (`TA YYYY`) `.xlsx` workbook for territorial all-vehicle and heavy-freight driven km per county.

### Database, Lakehouse & Transformation Layer (`dbt_project/`, `data/`)
* `data/lakehouse.duckdb`: In-process analytical DuckDB database reading Parquet and JSON partitions.
* [`dbt_project/seeds/county_centroids.csv`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/dbt_project/seeds/county_centroids.csv): Spatial baseline seed mapping 21 Swedish counties, capitals, coordinates, and police regions.
* `dbt_project/models/staging/`:
  * `stg_polisen_events.sql`: Cleansed, deduplicated police dispatches normalizing possessive `-s län` county names with GPS nearest-centroid fallback and including all `Trafikolycka%` subtypes.
  * `stg_polisen_articles.sql`: Full Polisen editorial articles with singular county normalization + GPS fallback and NLP flags (`has_injury`, `has_road_blockage`, `extracted_roads`, `vehicle_types`, `has_heavy_vehicle`, `has_vulnerable_road_user`, `is_multi_vehicle_type`).
  * `stg_smhi_forecasts.sql`: Unnested hourly weather parameters from 10-day `snow1g` forecasts (`forecasts_*T*Z.json.gz`, year-agnostic) with lead-time calculation.
  * `stg_swedish_calendar.sql`: Deterministic Swedish calendar, regional school breaks, holidays/*klämdagar*, banking paydays, commute solar darkness/glare, and `calendar_vkt_multiplier`.
  * `stg_trafikverket_road_state.sql`: Unnested daily 21-county Trafikverket RWIS asphalt temperature, *väglag* hazard share, and active/scheduled `Vägarbete` counts.
  * `stg_county_tourism.sql`: Monthly county guest nights per 1k residents and seasonal tourism multipliers (`NV1701T5BM` + manual override).
  * `stg_viltolyckor.sql`: Historical wildlife accident records (~395,000 rows) normalized to county centroids.
  * `stg_vehicle_exposure.sql`: Multi-class active vehicle fleet exposure + Trafikverket territorial state-road VKT ratio & heavy freight share joined with SCB county population.
  * `stg_strada_monthly_accidents.sql`: Official STRADA multi-year monthly casualty matrix (2007–2025+) unnested and typed.
* `dbt_project/models/intermediate/`:
  * `int_county_weather_incidents.sql`: Gap-safe 24h weather lags, complete-day Polisen filter (`>=30` daily events), and spatio-temporal joins.
  * `int_county_wildlife_prior.sql`: Pre-2026 historical county × ISO-week wildlife crash rate, moose, roe deer, and wild boar shares (with monthly fallback).
  * `int_county_monthly_baseline.sql`: Dynamically calculates 19-year monthly baseline means, daily baseline rates, and seasonal multipliers from continuous STRADA lakehouse data.
* `dbt_project/models/marts/`:
  * `mart_strada_monthly_kpis.sql`: Continuous official road casualty macro KPIs with YoY growth, 12-month trailing sums, and vehicle-normalized rates.
  * `mart_county_risk_daily.sql`: Primary training feature store table with calendar, dynamic STRADA baseline prior, non-linear weather risk indicators, and exposure offsets.
  * `mart_forecast_10d_features.sql`: Forward-looking 10-day inference feature matrix joined with dynamic STRADA baseline prior.
* `data/ingestion_metadata.db`:
  * `fetch_logs`: Schema `(id, source_name, fetch_timestamp, status, records_fetched, error_message, duration_sec)`.
  * `test_runs`: Schema `(id, timestamp, duration_sec, total_tests, passed, failed, skipped, error_count, failed_node_ids)`.
  * `source_configs`: Schema `(source_name, interval_hours, max_age_hours, last_updated)`.

### Predictive Modeling Subsystem (`models/`)
*Scoped documentation:* [`models/README.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/models/README.md)
* [`models/feature_store.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/models/feature_store.py):
  * `load_training_data(target)`: Extracts 5-pillar feature matrix $X$, target series $y$, and log-exposure offset from DuckDB marts.
  * `load_forecast_features()`: Extracts forward 10-day NWP, daylight, mobility, fleet, and wildlife prior features for inference.
  * `load_observed_crash_profile()`: Aggregates observed vehicle-type and severity breakdown from `stg_polisen_articles`.
* [`models/evaluate.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/models/evaluate.py):
  * `poisson_deviance(y_true, y_pred)`: Evaluates Poisson loss deviance.
  * `compute_numerical_metrics(y_true, y_pred)`: Computes deviance, RMSE, and MAE.
  * `compute_county_empirical_thresholds(y_history, county_codes)`: Calculates local percentiles ($P_{50}, P_{75}, P_{90}$).
  * `map_to_risk_tiers(y_values, county_codes, thresholds)`: Maps predictions to LOW, MODERATE, HIGH, SEVERE tiers.
  * `compute_risk_classification_metrics(y_true, y_pred)`: Computes Macro-F1 and Severe Risk Recall.
* [`models/train_predictor.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/models/train_predictor.py):
  * `compute_log_vkt_rate()`: Anchors LightGBM Poisson `init_score` to exact empirical VKT incidence rate.
  * `train_lightgbm_poisson()`: Fits coordinate-free LightGBM Poisson regressor with VKT exposure offsets.
  * `predict_with_offset()`: Evaluates `exp(raw_score + init_score)` to preserve exposure scaling at inference/validation.
  * `train_glm_poisson()`: Fits Poisson GLM baseline.
  * `run_training(target, model_type)`: Executes strict expanding-window walk-forward out-of-sample evaluation and serializes the production bundle.
* [`models/inference.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/models/inference.py):
  * `build_calm_weather_features()`: Builds dry, calm counterfactual feature matrix preserving county exposure and calendar features.
  * `run_inference(model_path, output_json)`: Scores 10-day expected accident load (`predicted_incidents`, `p10_incidents`–`p90_incidents`), `expected_blockages`, and `accidents_per_100m_vkt` across all 21 counties into JSON.

### Tests Subsystem (`tests/`)
* [`tests/conftest.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/conftest.py):
  * `isolated_metadata_db`: Pytest fixture injecting temporary SQLite database per test.
  * `pytest_sessionfinish`: Hook recording test suite execution metrics directly into `test_runs`.
* [`tests/log_reporter.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/log_reporter.py):
  * CLI tool (`python -m tests.log_reporter`) displaying historical test runs and regression nodes.

---

## 3. Implementation to Test Mapping

Every implementation file is matched with dedicated fast-running unit tests:

| Source File | Test File | Test Focus & Verification |
| :--- | :--- | :--- |
| [`ingestion/polisen_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/polisen_fetcher.py) | [`tests/test_polisen_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/test_polisen_fetcher.py) | API parsing, sliding window deduplication, integer ID normalization. |
| [`ingestion/polisen_article_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/polisen_article_fetcher.py) | [`tests/test_polisen_article_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/test_polisen_article_fetcher.py) | Full editorial article text extraction, domain signal parsing, cached deduplication. |
| [`ingestion/polisen_summary_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/polisen_summary_fetcher.py) | [`tests/test_polisen_summary_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/test_polisen_summary_fetcher.py) | Unbundling regional summary events, backward compatibility routing. |
| [`ingestion/smhi_forecast_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/smhi_forecast_fetcher.py) | [`tests/test_smhi_forecast_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/test_smhi_forecast_fetcher.py) | `snow1g` v1 parameter parsing, gzip hashing, unchanged skip logic. |
| [`ingestion/source_registry.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/source_registry.py) | [`tests/test_source_registry.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/test_source_registry.py) | Schema validation, freshness checks, missing file handling. |
| [`ingestion/scb_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/scb_fetcher.py) | [`tests/test_scb_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/test_scb_fetcher.py) | SCB PxWebApi payload parsing, county code normalization. |
| [`ingestion/scb_guest_nights_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/scb_guest_nights_fetcher.py) | [`tests/test_scb_guest_nights_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/test_scb_guest_nights_fetcher.py) | SCB `NV1701T5BM` monthly guest nights parsing, tourism seasonality, and manual override blending. |
| [`ingestion/historical_accidents_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/historical_accidents_fetcher.py) | [`tests/test_historical_accidents_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/test_historical_accidents_fetcher.py) | Historical log parsing and batch extraction. |
| [`ingestion/db_logger.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/db_logger.py) | [`tests/test_historical_accidents_logging.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/test_historical_accidents_logging.py) | SQLite transaction integrity, duration recording, schema creation. |
| [`ingestion/viltolyckor_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/viltolyckor_fetcher.py) | [`tests/test_viltolyckor_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/test_viltolyckor_fetcher.py) | ZSTD Parquet conversion, deduplicated globbing, DuckDB scan verification. |
| [`ingestion/trafikverket_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/trafikverket_fetcher.py) | [`tests/test_trafikverket_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/test_trafikverket_fetcher.py) | Compact 21-county RWIS asphalt temp/grip, RoadCondition, and Situation aggregation + idempotent snapshot storage. |
| [`ingestion/trafikverket_bransch_scraper.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/trafikverket_bransch_scraper.py) | [`tests/test_trafikverket_bransch_scraper.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/test_trafikverket_bransch_scraper.py) | Dynamic `.xlsx` discovery on Trafikverket Bransch and `TA YYYY` territorial state-road VKT parsing. |
| [`models/feature_store.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/models/feature_store.py) | [`tests/test_feature_store.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/test_feature_store.py) | Loading training and forward 10-day feature matrices from DuckDB marts. |
| [`models/evaluate.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/models/evaluate.py) | [`tests/test_evaluate.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/test_evaluate.py) | Poisson deviance, RMSE/MAE metrics, empirical risk tiering, F1/recall. |
| [`models/train_predictor.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/models/train_predictor.py) & [`models/inference.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/models/inference.py) | [`tests/test_predictor.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/test_predictor.py) | Walk-forward LightGBM Poisson fitting, non-negative prediction, STRADA baseline multipliers, online residual calibration. |
| [`visualization/export_static_map.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/visualization/export_static_map.py) | [`tests/test_visualization.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/test_visualization.py) | Standalone Leaflet Executive Showcase HTML generation, date scrubber, dynamic KPI cards, manifest.json contract export. |
| [`.github/workflows/polisen_fetcher.yml`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/.github/workflows/polisen_fetcher.yml) & [`.github/workflows/smhi_forecast_fetcher.yml`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/.github/workflows/smhi_forecast_fetcher.yml) | [`tests/test_github_workflows.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/test_github_workflows.py) | Scheduled GitHub Actions workflows (2h Polisen, 3h SMHI) with concurrency locking and local task cleanup verification. |
| [`.github/workflows/daily_pipeline.yml`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/.github/workflows/daily_pipeline.yml) & [`.github/workflows/ci.yml`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/.github/workflows/ci.yml) | [`tests/test_github_workflows.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/test_github_workflows.py) | Automated daily `dbt` + training + inference + UI refresh Action (05:30 UTC) and push/PR CI verification (`dbt test` + `pytest`). |
| [`specs/portfolio_14_evenings.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/specs/portfolio_14_evenings.md) | [`specs/roadmap.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/specs/roadmap.md) | 14-evening portfolio sprint checklist (CI, README overhaul, benchmarks, SHAP, UI drawers, case study). |
| [`tests/conftest.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/conftest.py) | Automatic verification | Audits every pytest session finish to `data/ingestion_metadata.db`. |
| [`scripts/build_swedish_calendar_seed.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/scripts/build_swedish_calendar_seed.py) | [`tests/test_calendar.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/test_calendar.py) | Deterministic Swedish holidays, *klämdagar*, *sportlov*, banking paydays, commute darkness/glare, and dynamic VKT scaling. |
| [`README.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/README.md) & [`AGENTS.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/AGENTS.md) | [`tests/test_docs_hygiene.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/test_docs_hygiene.py) | Enforces relative GitHub links (zero `file://` URIs), Mermaid/showcase presence, and continuous README/roadmap sync rules. |

---

## 4. Extension Navigation: Where to Add Code

* **New Data Feed:** Implement in `ingestion/<source>_fetcher.py`, add `data/<source>/metadata.json`, register in `ingestion/source_registry.py`, add `tests/test_<source>_fetcher.py`.
* **New SQL Transformation:** Add `.sql` model under `dbt_project/models/staging/`, `intermediate/`, or `marts/`. Declare model contracts in `schema.yml`.
* **New Machine Learning Model:** Implement in `models/`, add hyperparameter search in `models/train_predictor.py`, author unit tests in `tests/test_models.py`.
* **New Pipeline Task / Step:** Add step function to `scripts/run_daily_pipeline.py`, write mock unit test in `tests/test_pipeline_runner.py`.
* **New UI Widget or Map Layer:** Add component in `visualization/app.py` or export script in `visualization/export_static_map.py`.
