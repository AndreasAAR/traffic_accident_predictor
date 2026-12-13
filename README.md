# Swedish Regional Traffic Incident Predictor

[![CI Test Suite](https://github.com/AndreasAAR/traffic_accident_predictor/actions/workflows/ci.yml/badge.svg)](https://github.com/AndreasAAR/traffic_accident_predictor/actions/workflows/ci.yml)
[![Daily Pipeline](https://github.com/AndreasAAR/traffic_accident_predictor/actions/workflows/daily_pipeline.yml/badge.svg)](https://github.com/AndreasAAR/traffic_accident_predictor/actions/workflows/daily_pipeline.yml)
[![Polisen Fetcher](https://github.com/AndreasAAR/traffic_accident_predictor/actions/workflows/polisen_fetcher.yml/badge.svg)](https://github.com/AndreasAAR/traffic_accident_predictor/actions/workflows/polisen_fetcher.yml)
[![SMHI & Trafikverket Fetcher](https://github.com/AndreasAAR/traffic_accident_predictor/actions/workflows/smhi_forecast_fetcher.yml/badge.svg)](https://github.com/AndreasAAR/traffic_accident_predictor/actions/workflows/smhi_forecast_fetcher.yml)
[![Live Showcase](https://img.shields.io/badge/Live_Demo-GitHub_Pages-2563eb?logo=leaflet)](https://andreasaar.github.io/traffic_accident_predictor/docs/)

## Project State
**Status:** In Development (WIP — Pivoting to All-Cause Traffic Incident Prediction; see [`specs/DECISIONS.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/specs/DECISIONS.md) ADR-013)
This project is an end-to-end analytical data lakehouse predicting **all-cause regional traffic incident risk** across Sweden's 21 counties up to 10 days ahead. Rather than modeling weather in isolation, risk is decomposed across four pillars:
1. **Regional Exposure & Multi-Class Fleet Mix** (Trafikanalys registered vehicles by class + SCB demographics)
2. **Swedish Mobility & Calendar Dynamics** (weekday/weekend, *röda dagar*, school breaks, payday weekends/*löningshelg*)
3. **County-Latitude Daylight & Twilight** (astronomical sunrise/sunset & rush-hour darkness across Sweden's latitudes)
4. **Meteorological Hazards** (SMHI `snow1g` 10-day forecasts as a conditional risk multiplier: *halka*, snow, freezing rain, wind gusts)

In addition, full scraped Polisen articles extract **vehicle & road-user types** (`passenger_car`, `heavy_truck`, `bus`, `motorcycle_moped`, `tractor_work_vehicle`, `bicycle_scooter`, `pedestrian`, `rail` — 91.2% overall / 94.5% non-wildlife coverage), enabling heavy-vehicle vs. vulnerable-road-user analytics and future multi-segment risk forecasting.

## Tech Stack
* **Storage / Lake:** Structured Parquet & JSON partitioned data lake (`data/`)
* **Analytical Engine:** DuckDB (in-process vectorized SQL engine)
* **Data Transformation:** dbt-duckdb (Staging, Intermediate joins, Marts, and automated tests)
* **Orchestration:** Python Task Runners scheduled via Windows Task Scheduler / Cron
* **Modeling & MLOps:** LightGBM (Poisson Regressor) + Poisson GLM, SHAP (`TreeExplainer`), MLflow (local SQLite)
* **Frontend / Presentation:** Streamlit interactive dashboard + Static Folium / Leaflet HTML export for GitHub Pages

## Documentation & Architecture
* **Agent Navigation & Operating Rules:** [`AGENTS.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/AGENTS.md)
* **High-Level Blueprint & Data Flow:** [`specs/ARCHITECTURE.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/specs/ARCHITECTURE.md)
* **Repository Code Map & Symbols:** [`specs/CODEMAP.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/specs/CODEMAP.md)
* **Architectural Decision Records (ADRs):** [`specs/DECISIONS.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/specs/DECISIONS.md)
* **Development Guidelines & Maintenance:** [`specs/GUIDELINES.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/specs/GUIDELINES.md)
* **Project Roadmap:** [`specs/roadmap.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/specs/roadmap.md)
* **Scoped Module Documentation:** Each subsystem directory maintains its own scoped documentation suite (`mission.md`, `ARCHITECTURE.md`, `CODEMAP.md`, `DECISIONS.md`, `roadmap.md`, `README.md`):
  * [`ingestion/`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/README.md) — Raw API fetchers, deduplication, and SQLite logging.
  * [`dbt_project/`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/dbt_project/README.md) — DuckDB ELT modeling, staging/intermediate/marts, and 21 centroid joins.
  * [`models/`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/models/README.md) — LightGBM Poisson models, exposure offsets, risk tiers, and SHAP gates.
  * [`mlops/`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/mlops/README.md) — SQLite MLflow registry, Pydantic schemas, and Evidently drift tracking.
  * [`scripts/`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/scripts/README.md) — Pipeline runner design, Task Scheduler setups, and PowerShell scripts.
  * [`visualization/`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/visualization/README.md) — Streamlit UI controls and Folium static HTML map export.
  * [`tests/`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/README.md) — Pytest suite, offline mocks, and SQLite audit reporting.
* **Webpage & Master Portfolio Guides:**
  * [`docs/WEBPAGE_GUIDE.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/docs/WEBPAGE_GUIDE.md) — Briefing for the webpage repo: project goal, architecture, GitHub Pages deployment, and multi-repo embedding.
  * [`docs/PORTFOLIO_INTEGRATION.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/docs/PORTFOLIO_INTEGRATION.md) — Integration patterns, peeking instructions, and manifest contract specification.
  * [`docs/manifest.json`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/docs/manifest.json) — Machine-readable real-time project metrics, benchmarks, and forecast summary.
  * Live Static Showcase: [`docs/index.html`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/docs/index.html) (`https://andreasaar.github.io/traffic_accident_predictor/`)

## Spatial Architecture & Regional KPI Framework

All geospatial aggregation, meteorological forecasts, and incident predictions are standardized on **Sweden's 21 County Centroids** (regional capitals / administrative centers defined in [`dbt_project/seeds/county_centroids.csv`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/dbt_project/seeds/county_centroids.csv)):

* **Why 21 County Centroids?**
  * **Zero-Inflation Mitigation:** Fine-grained municipal data (290 *kommuner*) is >98% zero-incident days. County aggregation yields stable, non-zero count distributions ideal for Poisson modeling.
  * **Compute & Lakehouse Feasibility:** Fetching SMHI point forecasts for 21 centroids takes seconds (~210 forecast rows/day) vs. 69,600 points for 290 municipalities, allowing instant local vectorized execution in DuckDB with zero server overhead.
  * **Operational Fit:** Emergency dispatch (*Räddningstjänsten*, *Polismyndigheten*, *Ambulans*) coordinates mutual aid, patrol staging, and road maintenance alerts at county and regional command levels.
  * **Climatic & Traffic Corridors:** County capitals coincide with primary transit hubs (E4, E6, E18, E20) and major SMHI observation stations, serving as reliable meteorological proxies for county-wide traffic.

* **How KPIs Relate to Centroids:**
  * **Expected Incident Count ($\hat{y}_{i,t}$):** Daily Poisson predictions per centroid, scaled by county vehicle exposure offsets ($\log(\text{Registered Passenger Cars}_i)$).
  * **Localized Risk Tiers (🟢 🟡 🟠 🔴):** Calibrated against each centroid's own historical percentile distribution ($P_{50}, P_{75}, P_{90}$), ensuring warnings reflect true capacity stress rather than raw population differences.
  * **Centroid-Anchored Hazard Indices:** Point forecasts evaluate black ice (*halka*), road ice index, snow accumulation rate, freezing rain, and wind gust hazards directly at the centroid coordinates.
  * **Evaluation & Tracking KPIs:** Centroid-level Poisson deviance, out-of-time MAE/RMSE, and $\ge 24\text{h}$ severe spike recall tracked in SQLite/MLflow.

## Checklist of Tasks
- [x] Context, Architecture Specs & Documentation Setup (`specs/`)
- [x] Spatial Baseline Definition (21 Swedish County Centroids)
- [x] Ingestion Pipelines (Polisen API, SMHI snow1g 10-day forecast, SMHI MetObs stations)
- [x] Baseline Demographics & Exposure (SCB population, Trafikanalys registered passenger vehicles)
- [x] Wildlife Accidents Ingestion (NVR historical & active datasets)
- [x] SQLite Metadata Logging & Lineage Tracking (`data/ingestion_metadata.db`)
- [x] Analytical & Anti-Leakage Modeling Specification (`specs/model_specs.md`, `specs/analysis_design.md`)
- [x] dbt Data Modeling (`dbt_project/` with `dbt-duckdb` staging, intermediate, and marts)
- [x] Feature Store Assembly & LightGBM Poisson Training (`models/`, deviance: 0.504)
- [x] MLOps Automated Batch Inference & Online Residual Calibration (`models/inference.py`, `scripts/`)
- [x] Interactive Sweden Risk Map UI & Static GitHub Pages Executive Showcase (`docs/index.html`, `docs/manifest.json`)
