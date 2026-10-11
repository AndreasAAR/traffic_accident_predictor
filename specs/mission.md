# Mission Statement: Project Traffic Incident Weather Prediction[cite: 1]

## 1. Primary Objective
Build an end-to-end, locally hosted data lakehouse that predicts regional traffic incident probabilities across Sweden by correlating Swedish Police incident records with SMHI meteorological observations and forecasts.

## 2. Core Purpose
* **Operational Value:** Act as a decision-support prototype for Swedish emergency services (*Räddningstjänsten*, *Polisen*, *Ambulans*) to proactively optimize personnel dispatch and regional preparedness ahead of adverse weather events.
* **Portfolio Value:** Serve as a production-grade portfolio project showcasing modern Data Engineering, Data Lakehouse design, and MLOps patterns in a reproducible, modular architecture.

## 3. Guiding Principles
* **Test-Driven Development (TDD):** Every ingestion script, dbt model, and ML pipeline step is accompanied by unit and regression tests (`pytest`) using mocked dependencies. Prevents overwriting, refactoring or deleting important features.
* **Idempotency & Resilience:** All data ingestion flows are strictly idempotent. The system gracefully accommodates local execution constraints (WSL2 networking, modest hardware limits).
* **Continuous Documentation:** Maintain living project documentation across root and directory-level READMEs, logging all architectural decisions and bug resolutions.
* **Dual Presentation Modes:** Deliver both an interactive local Streamlit application with live streaming feeds and a zero-dependency static HTML/Leaflet map export for immediate recruiter viewing on GitHub.

* **Explainability, Traceability & Zero-Leakage:** Every model prediction must be 100% traceable to physical meteorological causes (temperature, precipitation, ice transitions) using SHAP and rate ratios. Temporal walk-forward validation and strict feature embargoes prevent lookahead or target leakage, ensuring real-world operational trust and production-readiness.

* **Data Treatment:** Do not assume anything not explicitly stated in the data source documentation or webpage, if something is unclear, make an educated guess and write it down in the metadata.md file for that source. Also use that logic and write down when youve added a update or download ratio for that source, so that we dont fetch more often than necessary. Make a log database of when weve fetched each file, so as to make it easier for you to skip updating/downloading if its not necessary, and making the looktrough speedier. duckdb, sqlite, postgres- whatever seems appropriate. Try to use the most optimal storage format for each file type, e.g. use parquet for tabular data, json for semi-structured data, and csv for raw data that needs to be human-readable, json fallback if unsure. Use timestamps on rows as well in data, append ingest time. Append extra lineage info about where data comes from and how its processed in each step. e.g. polisen api + smhi weather observation + historical accident counts per region + scb population density per region + trafikanalys registered vehicles per region, so its easier for us to follow history of a metric.