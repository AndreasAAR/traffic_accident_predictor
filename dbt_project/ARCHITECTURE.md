# dbt Transformation Subsystem Architecture (`dbt_project/`)

## 1. Architectural DAG & Data Flow

The transformation engine operates directly against partitioned Parquet and JSON files in `data/`, structured into a 3-layer DAG:

```
                  ┌────────────────────────────────────────┐
                  │ Raw Lake Partitions (`data/**/*.json`) │
                  └───────────────────┬────────────────────┘
                                      │
                                      ▼
                  ┌────────────────────────────────────────┐
                  │            1. Staging Layer            │
                  │ (Clean types, parse timestamps, dates) │
                  │  stg_polisen, stg_smhi, stg_vehicles   │
                  └───────────────────┬────────────────────┘
                                      │
                                      ▼
                  ┌────────────────────────────────────────┐
                  │         2. Intermediate Layer          │
                  │ (Spatio-temporal joins to 21 centroids)│
                  │      int_county_weather_incidents      │
                  └───────────────────┬────────────────────┘
                                      │
                                      ▼
                  ┌────────────────────────────────────────┐
                  │             3. Marts Layer             │
                  │ (Feature store for LightGBM & Serving) │
                  │  mart_risk_daily, mart_forecast_10d    │
                  └────────────────────────────────────────┘
```

---

## 2. Layer Definitions & Contracts

1. **Seeds (`seeds/`):**
   * [`county_centroids.csv`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/dbt_project/seeds/county_centroids.csv): Defines the spatial baseline for Sweden's 21 counties (county code, name, regional capital, lat, lon, and police region).

2. **Staging Models (`models/staging/`):**
   * Standardize heterogeneous source schemas into clean relational views.
   * Parse Swedish timestamps into UTC timestamps, trim strings, and cast numeric fields.

3. **Intermediate Models (`models/intermediate/`):**
   * Perform spatio-temporal joins matching police incident events with the nearest weather observation and county centroid within a 1–3 hour window.
   * Eliminate null joins with strict boundary assertions.

4. **Marts Models (`models/marts/`):**
   * Assemble daily county training matrices and 10-day forward inference matrices.
   * Engineer domain features: freezing transitions (*halka*), road ice risk index, snow accumulation rates, and exposure offsets.

---

## 3. Storage & Execution Engine

* **Adapter:** `dbt-duckdb` running in-process via C++ bindings.
* **Target Database:** Local DuckDB lakehouse file (`data/lakehouse.duckdb`).
* **Zero Movement:** Reads source JSON/Parquet partitions directly from disk using DuckDB's `read_json_auto()` and `read_parquet()`.
