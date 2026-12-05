# dbt Transformation Subsystem Roadmap (`dbt_project/`)

## Completed Milestones
- [x] Initialized dbt project structure with `dbt_project.yml` and `profiles.yml` targeting DuckDB.
- [x] Defined spatial baseline seed [`county_centroids.csv`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/dbt_project/seeds/county_centroids.csv) mapping 21 counties, administrative capitals, coordinates, and police regions.
- [x] Configured DuckDB database file target at `data/lakehouse.duckdb`.
- [x] Implemented `models/staging/stg_polisen_events.sql` reading directly from raw JSON lake partitions.
- [x] Implemented `models/staging/stg_smhi_forecasts.sql` unnesting hourly parameters from `.json.gz` snapshots.
- [x] Implemented `models/staging/stg_viltolyckor.sql` reading 395,000+ wildlife collision records from ZSTD Parquet lake partitions.
- [x] Implemented `models/staging/stg_vehicle_exposure.sql` joining vehicle registration counts to county centroids.
- [x] Built `models/intermediate/int_county_weather_incidents.sql` performing spatio-temporal joins.
- [x] Materialized `models/marts/mart_county_risk_daily.sql` as the primary training feature store for LightGBM.
- [x] Materialized `models/marts/mart_forecast_10d_features.sql` for forward batch scoring.
- [x] Added automated dbt test suite in `models/schema.yml` (24 passing tests asserting foreign keys, not-null constraints, and zero null joins).

## Planned Improvements
- [ ] Generate interactive lineage DAG via `dbt docs generate` for GitHub Pages export.
- [ ] Add historical SMHI observation station spatio-temporal backfill layer.
