# Swedish Traffic Incident Risk & Weather Forecast Lakehouse

## Project State
**Status:** In Development
This project aims to build an end-to-end data platform predicting traffic incident probabilities across Sweden based on SMHI meteorological forecasts.

## Tech Stack
* **Storage / Lake:** MinIO (S3 API)
* **Table Format:** Apache Iceberg
* **Catalog:** PostgreSQL
* **Compute:** Trino
* **Data Transformation:** dbt-trino
* **Orchestration:** Apache Airflow
* **MLOps:** MLflow
* **Frontend:** Streamlit + PyDeck/Folium

## Checklist of Tasks
- [x] Context & Documentation Setup
- [ ] Spatial Data Retrieval (Swedish county boundaries)
- [ ] Test-Driven API Fetcher (Polisen)
- [ ] SMHI Meteorological API Integration
- [ ] Docker Compose Configurations (MinIO, Trino, Airflow, MLflow, Postgres)
- [ ] dbt Modeling (Staging, Intermediate, Marts)
- [ ] ML Model Training & MLflow Tracking
- [ ] Frontend Development (Risk Map Dashboard)
