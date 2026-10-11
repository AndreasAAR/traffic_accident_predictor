# Project Roadmap: Traffic Incident Weather Prediction Platform[cite: 1]

## Phase 1: Scaffolding, Documentation & Geospatial Baselines
- [ ] Initialize modular directories: `/ingestion`, `/airflow`, `/dbt_project`, `/tests`, `/data`.
- [ ] Establish initial documentation: root `README.md`, `test_run_log.txt`, and section READMEs.
- [ ] Acquire and validate Swedish geographic boundary files (WGS84 GeoJSON for *län* and police regions).
- [ ] Configure `pytest` scaffolding and mock fixtures for API ingestion testing.
- [x] Fetch data of living people in each area of Sweden so as to weigh accident counts.
- [x] Also fetch historical accident counts per region to help ML predictions in general.



## Phase 2: Ingestion Daemons & Raw Storage
- [ ] Implement `ingestion/polisen_fetcher.py` with sliding-window deduplication logic.
- [] Implement polisen fetcher to be run via a terminal installed script that runs on computer daily, looking for new data and saving in this repo data/polisen.
- [ ] Configure background daemon execution via WSL and Windows Task Scheduler for 24/7 capture.
- [ ] Build SMHI weather observation and 7-day forecast ingestion scripts.
- [ ] Deploy local MinIO container as the S3-compatible raw data lake.
- [ ] Implement `viltolyckor_fetcher.py` to download historical and current wild animal accident data from Naturvårdsverket.
- [ ] Implement `trafikanalys_fetcher.py` to download road network and vehicle statistics.
- [] Apply fetching logging and logic as outlined in specs mds, e.g. only fetch new data, save metadata.md files for each dataset, and have a metadata logging database available to query for each sources latest fetch, how often to fetch, etc.

## Phase 2.1: Analytics
- [ ] Lets evaluate our data and what we can fetch, and createa a solid plan for how our predictions should work.
- [] Lets update model_specs.md file to reflect our findings and plan.
- [] Lets consider making the pipeline quicker, as well as how the structure for the continous MLops improving model should be laid out, in model_specs.md file.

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