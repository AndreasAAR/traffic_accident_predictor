# Ingestion Subsystem Mission & Scope (`ingestion/`)

## 1. Mission Statement
The **Ingestion Subsystem** is responsible for the reliable, idempotent, and serverless acquisition of raw Swedish public safety, meteorological, demographic, and road incident data. It lands raw, unmutated payloads into partitioned local storage (`data/<source>/`) and logs every execution to an audit database, operating without resident background services.

---

## 2. Core Objectives
1. **Strict Idempotency:** Guarantee that repeated or overlapping fetch runs never corrupt or duplicate records in the data lake.
2. **Resource-Efficient Execution:** Run as short-lived, headless Python processes invoked by native OS schedulers (Task Scheduler / WSL), maintaining a zero-memory idle footprint.
3. **Automated Lineage & Auditability:** Record all ingestion executions, timestamps, durations, row counts, and error stack traces into SQLite (`data/ingestion_metadata.db`).
4. **Declarative Contract Enforcement:** Validate all data sources against standardized `metadata.json` freshness and schedule contracts via [`ingestion/source_registry.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/source_registry.py).
5. **Decoupled Offline Testing:** Enable comprehensive unit testing without live network calls through strict API mocking.

---

## 3. Boundary & Non-Goals
* **In Scope:** API polling, response validation, deduplication, hash checking, gzip compression, raw lake partitioning, audit logging.
* **Out of Scope:** SQL transformations, feature engineering, and cross-source joins (handled exclusively by [`dbt_project/`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/dbt_project/README.md) and [`models/`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/models/README.md)).
