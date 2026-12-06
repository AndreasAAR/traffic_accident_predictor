# dbt Data Modeling (`dbt-duckdb`)

## 1. Overview & Architecture
This directory contains the SQL transformation pipeline powered by **dbt-duckdb**. It compiles modular SQL models, enforces schema contracts, executes automated tests, and materializes analytical views with zero external database dependencies.

DuckDB executes directly in-process against local Parquet and JSON files partitioned in `data/`, producing sub-second analytical execution on local hardware.

## Module Documentation Hub
* [`dbt_project/mission.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/dbt_project/mission.md) — Scope, transformation objectives, and database boundary.
* [`dbt_project/ARCHITECTURE.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/dbt_project/ARCHITECTURE.md) — 3-tier DAG (staging, intermediate, marts), DuckDB in-process engine.
* [`dbt_project/CODEMAP.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/dbt_project/CODEMAP.md) — Inventory of SQL models, seeds, and dbt CLI cheatsheet.
* [`dbt_project/DECISIONS.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/dbt_project/DECISIONS.md) — Architectural decisions (DuckDB over Trino, centroid standardization).
* [`dbt_project/roadmap.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/dbt_project/roadmap.md) — Model build milestones and upcoming mart implementations.

```
data/ (Raw JSON/Parquet) 
       │
       ▼
[ Staging Layer ]       ── Standardize timestamps, county names, and data types
       │
       ▼
[ Intermediate Layer ]  ── Spatio-temporal joins between incidents and weather observations
       │
       ▼
[ Marts Layer ]         ── Feature store tables for LightGBM training & 10-day forward inference
```

---

## 2. Directory Structure

```
dbt_project/
├── dbt_project.yml          # Core dbt configuration & model materializations
├── profiles.yml             # DuckDB database path connection config
├── models/
│   ├── staging/             # Cleaned schemas (stg_polisen, stg_smhi, stg_vehicles)
│   ├── intermediate/        # Spatio-temporal joins (int_county_weather_incidents)
│   └── marts/               # Marts (mart_risk_daily, mart_forecast_features)
└── tests/                   # Custom business logic & data integrity tests
```

---

## 3. Essential Commands & Cheatsheet

```bash
# 1. Run all dbt models against DuckDB
dbt run --profiles-dir .

# 2. Execute automated schema and data integrity tests
dbt test --profiles-dir .

# 3. Generate interactive data dictionary and visual lineage DAG
dbt docs generate --profiles-dir .

# 4. View documentation portal locally in browser
dbt docs serve
```

---

## 4. Modeling Guidelines
* **Granularity:** Always aggregate to the 21 Swedish County Centroids.
* **Idempotency:** Models must be strictly idempotent using `view` or `table` materializations.
* **Zero Nulls on Joins:** Intermediate models must assert valid weather station linkages within a 3-hour temporal window.
* **4-Pillar All-Cause Feature Direction (ADR-013):** `stg_polisen_articles.sql` now exposes `vehicle_types`, `has_heavy_vehicle`, `has_vulnerable_road_user`, and `is_multi_vehicle_type`. Next mart upgrades add county-latitude astronomical daylight/twilight, Swedish mobility calendar flags (*röda dagar*, school breaks, *löningshelg*), and multi-class Trafikanalys fleet exposure alongside SMHI weather hazards.
