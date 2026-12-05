# dbt Transformation Subsystem Architectural Decisions (`dbt_project/`)

## ADR-DBT-001: In-Process DuckDB over Trino or Postgres
* **Status:** Accepted
* **Context:** Distributed lakehouse stacks often use Trino, Postgres, or Hive Metastore for transformation logic, which require Docker daemon virtualization.
* **Decision:** Execute all SQL transformations in-process using `dbt-duckdb` pointing to local files.
* **Rationale:** Vectorized C++ execution in DuckDB performs complex joins and aggregations in milliseconds with zero idle memory consumption and no local server overhead.

---

## ADR-DBT-002: Spatial Aggregation Standardized on 21 County Centroids
* **Status:** Accepted
* **Context:** Modeling can be performed at the municipal (290 *kommuner*), road-link, or county (21 *län*) level.
* **Decision:** Standardize intermediate and mart transformations on Sweden's 21 County Centroids via [`county_centroids.csv`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/dbt_project/seeds/county_centroids.csv).
* **Rationale:** Mitigates extreme zero-inflation (>98% zeros at municipal level) and aligns data modeling with regional emergency services jurisdiction.

---

## ADR-DBT-003: 1-to-3 Hour Temporal Join Window
* **Status:** Accepted
* **Context:** Police incidents occur at exact timestamps, whereas meteorological observations and forecasts arrive at 1-hour or 3-hour intervals.
* **Decision:** Join incident events to weather observations within a bounded 1–3 hour temporal window.
* **Rationale:** Captures the immediate road surface and atmospheric conditions surrounding an incident while avoiding data loss from minor reporting delays.

---

## ADR-DBT-004: In-SQL Physics Feature Engineering
* **Status:** Accepted
* **Context:** Features like freezing transition (*halka*), snow intensity, and wind gust hazards could be computed in Python or in SQL.
* **Decision:** Implement core weather feature engineering directly in dbt SQL models using window functions (`LAG()`) and conditional expressions.
* **Rationale:** Keeps feature logic centralized, portable, and reproducible across both historical training and forward inference datasets.
