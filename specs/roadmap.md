# Project Roadmap: Swedish Regional Traffic Incident Predictor

> **Strategic Direction (ADR-013, 2026-12-06):** Pivoting from a weather-only risk lens to an **all-cause Swedish Regional Traffic Incident Predictor** structured around 4 risk pillars: (1) Multi-class fleet exposure, (2) Swedish mobility & calendar dynamics, (3) County-latitude daylight/twilight, and (4) SMHI weather hazards — plus Polisen vehicle-type & severity profiling.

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
- [x] Deploy DuckDB as the in-process analytical SQL engine reading Parquet and JSON lake partitions.
- [x] Validate sub-second analytical aggregations and ACID transactions on local lakehouse storage.
- [x] Implement automated data quality checks and schema enforcement via DuckDB/Pydantic/dbt.

## Phase 4: Data Modeling with dbt-duckdb
- [x] **Staging Layer:** Cleanse schemas, cast ISO timestamps, and sanitize Swedish text encodings via `dbt-duckdb` (`stg_polisen_events`, `stg_smhi_forecasts`, `stg_viltolyckor`, `stg_vehicle_exposure`).
- [x] **Effective filtering:** Standardize spatial granularity on the 21 Swedish County Centroids for high-speed processing.
- [x] **Intermediate Layer:** Build spatio-temporal joins matching incidents with SMHI weather forecasts within operational horizons (`int_county_weather_incidents`).
- [x] **Mart Layer:** Create aggregated historical daily risk features (`mart_county_risk_daily`) and forward-looking inference feature views (`mart_forecast_10d_features`).
- [ ] **Documentation & Lineage:** Generate interactive web documentation and lineage DAG via `dbt docs generate` for GitHub Pages export.

## Phase 5: Predictive Modeling & MLOps Tracking
- [x] Implement feature store extraction (`models/feature_store.py`) from DuckDB marts with exposure offsets.
- [x] Implement evaluation metrics suite (`models/evaluate.py`) with Poisson deviance, RMSE, MAE, empirical risk tiering ($P_{50}, P_{75}, P_{90}$), and Macro-F1.
- [x] Train baseline incident prediction models (LightGBM Poisson Regressor & Poisson GLM in `models/train_predictor.py`).
- [x] Implement forward 10-day risk scoring inference engine (`models/inference.py`) outputting GeoJSON-ready risk tiers.
- [ ] Initialize MLflow tracking server backed by local SQLite (`mlops/mlflow.db`).
- [ ] Implement SHAP explainability sentinel (`models/leakage_sentinel.py`) enforcing attribution ceiling.
- [ ] Build custom pipeline runner `scripts/run_daily_pipeline.py` (idempotent steps, skip-if-fresh via `ingestion_metadata.db`, retries, catch-up of missed days), with `pytest` tests first.
- [ ] Replace the overlapping Polisen scheduler scripts with one Task Scheduler job (`StartWhenAvailable`) that calls the runner.
- [ ] **3-Month Longitudinal Feature Ablation Review (M5.5):** Re-evaluate the inclusion of STRADA macro baseline features (`daily_baseline_rate`, `seasonal_multiplier`) in the LightGBM input matrix after accumulating ~90 days of daily Polisen ground-truth dispatches across the winter season (reference: ADR-009).
- [ ] (Optional, later) Wrap runner steps as Dagster assets if a lineage UI is wanted for the README.

## Phase 6: Visualization & Portfolio Delivery
- [x] Build interactive Streamlit application (`visualization/app.py`) with Folium risk choropleths and 10-day timeline slider.
- [x] Add real-time live feed panel for current weather telemetry and Polisen incident alerts.
- [x] Implement static HTML export script (`visualization/export_static_map.py`) generating `docs/index.html` for direct GitHub Pages preview.
- [ ] **Static UI Duplication & Multi-Project Web Showcase Adapter (M6.4):**
  - Duplicate the dual-tab Streamlit UI experience (`app.py`) into a zero-dependency static Single-Page Application (SPA) in `docs/index.html`.
  - Implement client-side interactive timeline slider, KPI cards, Leaflet choropleth, and Chart.js/SVG casualty trends consuming pre-rendered JSON.
  - Structure `docs/` with a pluggable `manifest.json` metadata contract so an umbrella GitHub Pages portfolio hub (`username.github.io`) can seamlessly mount and embed this project alongside other portfolio repositories.
- [ ] Complete end-to-end regression audit, verify SQLite test audit log (`test_runs` table), and publish repository documentation.

## Phase 7: All-Cause Traffic Incident Pivot & Vehicle-Type Intelligence (ADR-013)
- [x] Audit Polisen stream vehicle-type coverage (91.2% overall / 94.5% non-wildlife in full articles vs. 44.4% in API summaries).
- [x] Add Swedish vehicle & road-user NLP extraction (`vehicle_types`, `has_heavy_vehicle`, `has_vulnerable_road_user`, `is_multi_vehicle_type`) to `ingestion/polisen_article_fetcher.py`, backfill all cached articles offline, and expose in `stg_polisen_articles.sql`.
- [x] **Pillar 2 & 3 (Zero-API Feature Upgrades in dbt):**
  - Add county-latitude astronomical **daylight duration, sunrise/sunset, and rush-hour darkness** features for all 21 centroids.
  - Add **Swedish Mobility Calendar** features (`is_monday_morning`, `is_payday_window` / *löningshelg*, `is_holiday_travel_window`, `is_friday_rush`, `is_weekend`).
- [x] **Pillar 1 (Multi-Class Fleet Exposure):** Extend `ingestion/trafikanalys_fetcher.py` and `stg_vehicle_exposure.sql` to include county-level heavy trucks, light trucks, buses, motorcycles/mopeds, tractors, and SCB monthly population alongside passenger cars.
- [x] **Driver-Decomposed Scoring & UI Reframe:**
  - Upgrade `models/inference.py` and `visualization/export_static_map.py` to present **Total Relative Risk vs. County Normal** decomposed into **Calendar/Daylight/Wildlife vs. Weather** contributions (preserving county-normalized scales so large counties do not dominate).
  - Add an observed **Vehicle-Type & Severity Breakdown** view (`heavy_truck` blockage rate, vulnerable-road-user injury rate) from `stg_polisen_articles`.
- [ ] **Automated Daily Showcase Deployment:** Add a GitHub Actions workflow to rebuild `dbt` → inference → `docs/index.html` and keep GitHub Pages updated automatically.
- [ ] **Multi-Segment Predictive Sub-Models (60–90+ Day Gate):** Once continuous Polisen ingestion passes ~60–90 days, train dedicated Poisson sub-models for **Passenger Cars**, **Heavy Freight (`heavy_truck`/`bus`)**, and **Vulnerable Road Users (`bicycle_scooter`/`pedestrian`/`motorcycle_moped`)**.
- [ ] *(Optional Phase 7.5)* **Trafikverket Open API Integration:** Evaluate live roadworks (*vägarbete*) and traffic flow/situation feeds as a real-time non-weather operational feature once core zero-API pillars are validated.