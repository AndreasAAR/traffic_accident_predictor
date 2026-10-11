# Swedish Traffic Incident Risk & Weather Forecast Lakehouse

## Project State
**Status:** In Development
This project aims to build an end-to-end data platform predicting traffic incident probabilities across Sweden based on SMHI meteorological forecasts.

## Tech Stack
* **Storage / Lake:** Structured Parquet & JSON partitioned data lake (`data/`)
* **Analytical Engine:** DuckDB (in-process vectorized SQL engine)
* **Data Transformation:** dbt-duckdb (Staging, Intermediate joins, Marts, and automated tests)
* **Orchestration:** Python Task Runners scheduled via Windows Task Scheduler / Cron
* **Modeling & MLOps:** LightGBM (Poisson Regressor) + Poisson GLM, SHAP (`TreeExplainer`), MLflow (local SQLite)
* **Frontend / Presentation:** Streamlit interactive dashboard + Static Folium / Leaflet HTML export for GitHub Pages

## Checklist of Tasks
- [x] Context, Architecture Specs & Documentation Setup (`specs/`)
- [x] Spatial Baseline Definition (21 Swedish County Centroids)
- [x] Ingestion Pipelines (Polisen API, SMHI snow1g 10-day forecast, SMHI MetObs stations)
- [x] Baseline Demographics & Exposure (SCB population, Trafikanalys registered passenger vehicles)
- [x] Wildlife Accidents Ingestion (NVR historical & active datasets)
- [x] SQLite Metadata Logging & Lineage Tracking (`data/ingestion_metadata.db`)
- [x] Analytical & Anti-Leakage Modeling Specification (`specs/model_specs.md`, `specs/analysis_design.md`)
- [ ] dbt Data Modeling (`dbt_project/` with `dbt-duckdb`)
- [ ] Feature Store Assembly & LightGBM Poisson Training (`models/`)
- [ ] MLOps Automated Daily Batch Inference & Drift Sentinel (`mlops/`, `scripts/`)
- [ ] Interactive Sweden Risk Map UI & Static GitHub Pages Export (`visualization/`)
