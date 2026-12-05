# dbt Transformation Subsystem Code Map (`dbt_project/`)

## 1. Project Directory & Artifact Map

```
dbt_project/
├── dbt_project.yml          # Core dbt configuration, profile binding, and materializations
├── profiles.yml             # Connection parameters for local DuckDB (data/lakehouse.duckdb)
├── seeds/
│   └── county_centroids.csv # 21 Swedish County Centroids spatial reference
├── models/
│   ├── staging/             # Cleaned views of external raw feeds
│   │   ├── stg_polisen_events.sql
│   │   ├── stg_polisen_articles.sql
│   │   ├── stg_polisen_summaries.sql
│   │   ├── stg_smhi_forecasts.sql
│   │   └── stg_vehicle_exposure.sql
│   ├── intermediate/        # Spatio-temporal join models
│   │   └── int_county_weather_incidents.sql
│   └── marts/               # Final ML feature stores & analytical marts
│       ├── mart_county_risk_daily.sql
│       └── mart_forecast_10d_features.sql
└── tests/                   # Custom schema and relationship tests
```

---

## 2. Model & Seed Catalog

| Artifact | Type | Description |
| :--- | :--- | :--- |
| [`county_centroids.csv`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/dbt_project/seeds/county_centroids.csv) | Seed | 21 County Centroids (codes, capitals, coordinates, police regions) |
| `stg_polisen_events` | Staging View | Deduplicated dispatches, extracts event type, links to county centroids |
| `stg_polisen_articles` | Staging View | Full editorial article text, injury/roadblock/weather flags, road numbers |
| `stg_polisen_summaries` | Staging View | Unbundled regional daily summary posts (Sammanfattning) |
| `stg_smhi_forecasts` | Staging View | Flattens 10-day hourly forecast parameters (`t`, `pmean`, `pcat`, `gust`) |
| `stg_vehicle_exposure` | Staging View | County-level registered passenger vehicles and exposure denominators |
| `int_county_weather_incidents`| Intermediate | Spatio-temporal join of police incidents to centroids and weather metrics |
| `mart_county_risk_daily` | Mart Table | Daily county incident totals, exposure offset, and aggregated weather |
| `mart_forecast_10d_features` | Mart Table | 10-day forward feature store ready for batch inference scoring |

---

## 3. Essential dbt Commands

```bash
# Compile and run all models
dbt run --profiles-dir .

# Run schema and data integrity tests
dbt test --profiles-dir .

# Re-seed static reference data
dbt seed --profiles-dir .

# Generate and view documentation portal
dbt docs generate --profiles-dir .
dbt docs serve
```
