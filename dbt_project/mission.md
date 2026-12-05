# dbt Transformation Subsystem Mission & Scope (`dbt_project/`)

## 1. Mission Statement
The **dbt Transformation Subsystem** provides robust, in-process ELT data modeling using **`dbt-duckdb`**. It transforms raw, heterogeneous JSON and Parquet lake partitions into clean, tested, and standardized analytical marts and ML feature stores, operating with zero external database servers.

---

## 2. Core Objectives
1. **Vectorized In-Process SQL:** Execute all data staging, spatio-temporal joins, and feature engineering transformations directly in DuckDB using C++ vectorization.
2. **Spatial Standardization:** Anchor all regional aggregations, weather mappings, and incident counts to **Sweden's 21 County Centroids** ([`county_centroids.csv`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/dbt_project/seeds/county_centroids.csv)).
3. **Multi-Layered DAG Hygiene:** Maintain clean boundaries across Staging (`stg_`), Intermediate (`int_`), and Marts (`mart_`).
4. **Data Contract & Test Enforcement:** Guarantee zero nulls on critical joins, enforce unique primary keys, and assert boundary values on physical weather parameters.
5. **Zero Server Overhead:** Run entirely local and headless without Postgres, Snowflake, or Trino clusters.

---

## 3. Boundary & Non-Goals
* **In Scope:** SQL transformations, data type casting, spatio-temporal joins, feature table materialization, dbt schema testing, and documentation generation.
* **Out of Scope:** External HTTP polling (handled by [`ingestion/`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/README.md)) and gradient boosting model fitting (handled by [`models/`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/models/README.md)).
