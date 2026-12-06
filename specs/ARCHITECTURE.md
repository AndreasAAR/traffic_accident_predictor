# System Architecture & Technical Blueprint

## 1. Executive Summary & Purpose
The **Swedish Regional Traffic Incident Predictor** (`AndreasAAR/traffic_accident_predictor`) is an end-to-end analytical and machine learning platform predicting **all-cause regional road incident risk** across Sweden's 21 counties ($T+1$ to $T+10$ days).

Per **ADR-013**, meteorological forecasts from SMHI are treated as **one of four risk pillars** rather than the sole driver:
1. **Regional Exposure & Multi-Class Fleet Mix:** Trafikanalys county vehicle fleets (passenger cars, heavy trucks, buses, motorcycles/mopeds, A-traktorer) and SCB population.
2. **Swedish Mobility & Calendar Dynamics:** Day-of-week, Swedish public holidays (*röda dagar*), school holidays (*höstlov*, *sportlov*, *jultrafik*), and payday weekends (*löningshelg*).
3. **County-Latitude Daylight & Twilight:** Pure astronomical sunrise/sunset and rush-hour darkness duration across Sweden's steep north–south latitude gradient.
4. **Meteorological Hazards (Conditional Multiplier):** SMHI `snow1g` 10-day forecasts (*halka*/black ice, freezing transitions, snow intensity, freezing rain, wind gusts).

On the incident ground-truth side, full Polisen editorial articles are parsed for **vehicle & road-user types** (`vehicle_types`, `has_heavy_vehicle`, `has_vulnerable_road_user`, `is_multi_vehicle_type`), injury severity, road blockage, and highway identifiers (`E4`, `E6`, etc.), supporting segmented analytics today and multi-target sub-models (Passenger Cars, Heavy Freight, Vulnerable Road Users) as history accumulates.

Designed as a decision-support prototype for emergency services (*Räddningstjänsten*, *Polisen*, *Ambulanssjukvården*), the system outputs per-county **relative risk vs. county normal** decomposed by driver (Calendar/Daylight vs. Weather) so dispatchers can plan total load on both calm and storm days.

---

## 2. Lakehouse Architecture & Data Flow

```
   EXTERNAL SOURCES                INGESTION & STORAGE              ANALYTICAL ENGINE               MODELING & MLOPS               PRESENTATION
 ┌─────────────────┐             ┌─────────────────────┐         ┌────────────────────┐          ┌───────────────────┐          ┌──────────────────┐
 │ Polisen Events  │ ──────────► │ ingestion/          │ ──────► │ dbt_project/       │ ───────► │ models/           │ ───────► │ visualization/   │
 │ (Sliding ~500)  │             │ polisen_fetcher.py  │         │ (dbt-duckdb)       │          │ LightGBM Poisson  │          │ Streamlit UI     │
 └─────────────────┘             └──────────┬──────────┘         │                    │          │ Poisson GLM       │          │ (Interactive)    │
                                            │                    │ 1. Staging Views   │          └─────────┬─────────┘          └──────────────────┘
 ┌─────────────────┐             ┌──────────▼──────────┐         │    (Clean Types)   │                    │                             ▲
 │ SMHI Forecasts  │ ──────────► │ data/               │ ──────► │ 2. Intermediate    │                    ▼                             │
 │ (snow1g v1)     │             │ raw JSON & Parquet  │         │    (Spatio-Temp    │          ┌───────────────────┐                   │
 └─────────────────┘             │ lake partitions     │         │     Joins @ 21     │          │ mlops/            │                   │
                                 └──────────┬──────────┘         │     Centroids)     │ ───────► │ MLflow (SQLite)   │                   │
 ┌─────────────────┐                        │                    │ 3. Marts           │          │ SHAP Sentinel     │                   │
 │ SCB / Trafa /   │ ───────────────────────┘                    │    (Feature Store) │          │ Evidently Drift   │                   │
 │ NVR Demographics│                                             └────────────────────┘          └───────────────────┘                   │
 └─────────────────┘                                                        ▲                                                            │
                                                                            │                                                            │
                                                                            └────────────────── scripts/ ────────────────────────────────┘
                                                                                                (run_daily_pipeline.py via Task Scheduler)
```

---

## 3. Subsystems & Responsibilities

| Subsystem | Directory | Primary Responsibility | Key Boundaries & Quirks |
| :--- | :--- | :--- | :--- |
| **Ingestion** | [`ingestion/`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/README.md) | Lightweight headless fetchers for external Swedish APIs; handles deduplication, gzip hashing, and retry logic. | Never mutates analytical data. Logs every fetch operation to SQLite `fetch_logs`. Zero heavy daemons. |
| **Data Lake** | [`data/`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/data/) | Partitioned storage for raw and semi-structured snapshots (`data/<source>/`); holds metadata database. | Files are immutable snapshots. Each directory contains `metadata.json` SLA and `metadata.md` human documentation. |
| **Analytical Engine** | [`dbt_project/`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/dbt_project/README.md) | In-process vectorized transformations powered by **`dbt-duckdb`** reading raw lake partitions directly. | Aggregates all geospatial data to Sweden's 21 County Centroids. Enforces schema contracts and data integrity tests. |
| **Predictive Modeling** | [`models/`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/models/README.md) | Feature store assembly, LightGBM Poisson regressor fitting, 4-layer anti-leakage defenses, and forward scoring. | Models count distribution with $\log(\text{vehicles})$ offset. Enforces strict `TimeSeriesSplit` cross-validation. |
| **MLOps & Quality** | [`mlops/`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/mlops/README.md) | Experiment tracking via MLflow (local SQLite), Pydantic schema validation, SHAP attribution auditing, and drift tracking. | 100% local operation (<200 MB RAM). Automated deployment gate aborts if any feature exceeds 65% SHAP attribution. |
| **Automation** | [`scripts/`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/scripts/README.md) | Daily pipeline orchestrator (`run_daily_pipeline.py`) triggered by OS Task Scheduler (`StartWhenAvailable`). | Idempotent step execution with skip-if-fresh verification via `source_registry.py` and catch-up of missed runs. |
| **Serving & UI** | [`visualization/`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/visualization/README.md) | Decision-support dashboard in Streamlit + zero-dependency static Leaflet HTML map exporter for GitHub Pages. | Consumes pre-computed marts and inference predictions. Read-only presentation layer. |

---

## 4. Dependency Direction & System Invariants

1. **Strict Downstream Dependency:**
   $$\text{Ingestion} \longrightarrow \text{Lake Storage} \longrightarrow \text{DuckDB / dbt} \longrightarrow \text{Feature Marts} \longrightarrow \text{Models} \longrightarrow \text{Serving}$$
   * Downstream components consume upstream outputs; upstream components must never import or depend on downstream modules.
   * `ingestion/` never imports `models/` or `visualization/`.
2. **Network Isolation in Tests:**
   * All unit tests in `tests/` must run locally without outbound network access. External APIs (SMHI, Polisen, SCB) must be mocked using `unittest.mock` or fixture payloads.
3. **Audit Log Persistence:**
   * All ingestion operations and automated test suite outcomes log directly into [`data/ingestion_metadata.db`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/data/ingestion_metadata.db) (`fetch_logs` and `test_runs` tables).

---

## 5. Extension Points (How to Add Features)

* **Adding a New Data Source:**
  1. Create directory `data/<new_source>/` with `metadata.json` declaring schedule, SLA, and backfill properties.
  2. Implement fetcher in `ingestion/<new_source>_fetcher.py` using `db_logger.py` for audit logging.
  3. Register the dataset in [`ingestion/source_registry.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/source_registry.py).
  4. Author corresponding unit test in `tests/test_<new_source>_fetcher.py`.
* **Adding a New dbt Transformation Model:**
  1. Add SQL model under `dbt_project/models/staging/`, `intermediate/`, or `marts/`.
  2. Define model documentation and column tests in `schema.yml`.
  3. Run `dbt run` and `dbt test`.
* **Adding a Predictive Model or Experiment:**
  1. Implement model training pipeline in `models/`.
  2. Wrap evaluation with Poisson deviance metrics and SHAP leakage checks.
  3. Log artifacts, parameters, and metrics to local MLflow (`mlops/mlflow.db`).

---

## 6. Build, Test, and Validation Commands

```bash
# 1. Run full test suite with automated SQLite audit logging
python -m pytest tests -q

# 2. Inspect historical test suite runs and pass/fail audit
python -m tests.log_reporter --limit 5

# 3. Inspect ingestion source registry and data freshness
python -m ingestion.source_registry

# 4. Execute dbt transformation models and tests
cd dbt_project && dbt run --profiles-dir . && dbt test --profiles-dir . && cd ..

# 5. Launch local MLflow UI
mlflow server --backend-store-uri sqlite:///mlops/mlflow.db --default-artifact-root ./mlops/artifacts --port 5000

# 6. Launch interactive Streamlit application
streamlit run visualization/app.py
```
