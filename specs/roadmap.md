# Project Roadmap: Traffic Incident Weather Prediction Platform[cite: 1]

## Phase 1: Scaffolding, Documentation & Geospatial Baselines
- [ ] Initialize modular directories: `/ingestion`, `/airflow`, `/dbt_project`, `/tests`, `/data`.
- [ ] Establish initial documentation: root `README.md`, `test_run_log.txt`, and section READMEs.
- [ ] Acquire and validate Swedish geographic boundary files (WGS84 GeoJSON for *län* and police regions).
- [ ] Configure `pytest` scaffolding and mock fixtures for API ingestion testing.
- [x] Fetch data of living people in each area of Sweden so as to weigh accident counts.
- [x] Also fetch historical accident counts per region to help ML predictions in general.



## Phase 2: Ingestion Daemons & Raw Storage
- [x] Implement `ingestion/polisen_fetcher.py` with sliding-window deduplication logic.
- [x] Implement polisen fetcher scheduled daily via Windows Task Scheduler for automated capture.
- [x] Build SMHI weather observation and 10-day forecast ingestion scripts (`snow1g` endpoint).
- [ ] Deploy local MinIO container as the S3-compatible raw data lake.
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

## Phase 3: Lakehouse Infrastructure & Query Federation
- [ ] Deploy PostgreSQL to serve as the Hive/Iceberg metastore catalog[cite: 1].
- [ ] Deploy Trino with Apache Iceberg connectors to query raw and structured datasets[cite: 1].
- [ ] Validate ACID transaction support, schema enforcement, and snapshot isolation on Iceberg tables[cite: 1].



## Phase 4: Data Modeling with dbt-trino
- [ ] **Staging Layer:** Cleanse schemas, cast ISO timestamps, and sanitize Swedish text encodings.
- [] **Effective filtering** Create a good granularity for our prediction ranges, and adapt data to a suitable granularity, for increased speed of processing.
- [ ] **Intermediate Layer:** Build spatio-temporal joins matching incidents with the nearest SMHI weather stations within 1–3 hour windows.
- [ ] **Mart Layer:** Create aggregated historical daily risk features (`mart_regional_weather_incident_daily`) and forward-looking inference feature views.

## Phase 5: Predictive Modeling & MLOps Tracking
- [ ] Initialize MLflow tracking server and experiment registry.
- [ ] Train baseline incident prediction models (e.g., LightGBM / Poisson Regression for count data).
- [ ] Track evaluation metrics (RMSE, Poisson deviance, risk classification F1-macro) and register top models.
- [ ] Configure Apache Airflow DAG to trigger daily batch inference against SMHI forecast feeds[cite: 1].

## Phase 6: Visualization & Portfolio Delivery
- [ ] Build interactive Streamlit application with PyDeck/Folium risk choropleths.
- [ ] Add real-time live feed panel for current weather telemetry and Polisen incident alerts.
- [ ] Implement static HTML export script (`folium.Map.save`) for direct GitHub Pages preview.
- [ ] Complete end-to-end regression audit, verify `test_run_log.txt`, and publish repository documentation.