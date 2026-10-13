# Project Roadmap: Traffic Incident Weather Prediction Platform[cite: 1]

## Phase 1: Scaffolding, Documentation & Geospatial Baselines
- [ ] Initialize modular directories: `/ingestion`, `/dbt_project`, `/models`, `/mlops`, `/scripts`, `/tests`, `/data`.
- [ ] Establish initial documentation: root `README.md` and section READMEs.
- [ ] Acquire and validate Swedish geographic boundary files (WGS84 GeoJSON for *län* and police regions).
- [ ] Configure `pytest` scaffolding and mock fixtures for API ingestion testing.
- [x] Fetch data of living people in each area of Sweden so as to weigh accident counts.
- [x] Also fetch historical accident counts per region to help ML predictions in general.



## Phase 2: Ingestion Daemons & Raw Storage
- [x] Implement `ingestion/polisen_fetcher.py` with sliding-window deduplication logic.
- [x] Implement polisen fetcher scheduled daily via Windows Task Scheduler for automated capture.
- [x] Build SMHI weather observation and 10-day forecast ingestion scripts (`snow1g` endpoint).
- [x] Structure raw data lake partitions in `data/` using compact JSON and Parquet formats.
- [x] Implement `viltolyckor_fetcher.py` to download historical and current wild animal accident data from NVR.
- [x] Implement `trafikanalys_fetcher.py` to download road network and vehicle statistics.
- [x] Apply metadata logging database (`data/ingestion_metadata.db`) and create `metadata.md` documentation for all datasets.

## Phase 2.1: Analytics & Modeling Strategy
- [x] Evaluate all ingested datasets and formulate prediction objectives (Dual-Horizon strategy).
- [x] Create comprehensive `specs/model_specs.md` detailing mathematical formulation, feature store, and evaluation.
- [x] Create `specs/analysis_design.md` covering model selection (LightGBM vs Random Forest vs GLM), SHAP traceability, and 4-layer anti-leakage defense.
- [x] Define `mlops/README.md` documenting lightweight local tooling (MLflow, SHAP, Pydantic, Evidently, Task Scheduler).
- [x] Optimize pipeline speed and memory by standardizing on 21 County Centroid architecture.
- [x] Design continuous MLOps self-improving feedback loop with daily Polisen ground-truth verification.

## Phase 3: Fast Lakehouse Engine & DuckDB Storage
- [ ] Deploy DuckDB as the in-process analytical SQL engine reading Parquet and JSON lake partitions.
- [ ] Validate sub-second analytical aggregations and ACID transactions on local lakehouse storage.
- [ ] Implement automated data quality checks and schema enforcement via DuckDB/Pydantic.

## Phase 4: Data Modeling with dbt-duckdb
- [ ] **Staging Layer:** Cleanse schemas, cast ISO timestamps, and sanitize Swedish text encodings via `dbt-duckdb`.
- [x] **Effective filtering:** Standardize spatial granularity on the 21 Swedish County Centroids for high-speed processing.
- [ ] **Intermediate Layer:** Build spatio-temporal joins matching incidents with nearest SMHI weather stations within 1–3 hour windows.
- [ ] **Mart Layer:** Create aggregated historical daily risk features (`mart_regional_weather_incident_daily`) and forward-looking inference feature views.
- [ ] **Documentation & Lineage:** Generate interactive web documentation and lineage DAG via `dbt docs generate` for GitHub Pages export.

## Phase 5: Predictive Modeling & MLOps Tracking
- [ ] Initialize MLflow tracking server backed by local SQLite (`mlops/mlflow.db`).
- [ ] Train baseline incident prediction models (LightGBM Poisson Regressor & Poisson GLM).
- [ ] Track evaluation metrics (RMSE, Poisson deviance, risk classification F1-macro) and SHAP explainability artifacts.
- [ ] Build custom pipeline runner `scripts/run_daily_pipeline.py` (idempotent steps, skip-if-fresh via `ingestion_metadata.db`, retries, catch-up of missed days), with `pytest` tests first.
- [ ] Replace the overlapping Polisen scheduler scripts with one Task Scheduler job (`StartWhenAvailable`) that calls the runner.
- [ ] (Optional, later) Wrap runner steps as Dagster assets if a lineage UI is wanted for the README.

## Phase 6: Visualization & Portfolio Delivery
- [ ] Build interactive Streamlit application with PyDeck/Folium risk choropleths.
- [ ] Add real-time live feed panel for current weather telemetry and Polisen incident alerts.
- [ ] Implement static HTML export script (`folium.Map.save`) for direct GitHub Pages preview.
- [ ] Complete end-to-end regression audit, verify SQLite test audit log (`test_runs` table), and publish repository documentation.