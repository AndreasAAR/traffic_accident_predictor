# Ingestion Subsystem Architectural Decisions (`ingestion/`)

## ADR-ING-001: Short-Lived Headless CLI Execution vs. Resident Daemons
* **Status:** Accepted
* **Context:** Ingesting 2-hour sliding window data from Polisen and 3-hour forecasts from SMHI typically prompts teams to deploy continuous Celery, Airflow, or Kafka daemons.
* **Decision:** Ingestion fetchers are implemented as standalone, short-lived CLI Python scripts invoked by native OS Task Scheduler (Windows / WSL).
* **Rationale:** A resident service consumes 4–8 GB RAM continuously. Short-lived CLI runs exit immediately upon completion, leaving a 0 MB idle memory footprint on developer hardware.

---

## ADR-ING-002: SMHI `snow1g` v1 Migration with Gzip & Content Hashing
* **Status:** Accepted
* **Context:** The legacy SMHI endpoint `pmp3g` was decommissioned in March 2026. Frequent polling of raw JSON forecasts wastes storage space and stores duplicate forecasts when weather models have not refreshed.
* **Decision:** Standardize on SMHI `snow1g` v1 point forecasts, apply MD5 payload hashing (`is_forecast_unchanged`) to skip redundant snapshots, and store archived snapshots in `.json.gz` format.
* **Rationale:** Gzip cuts file size by $>85\%$, and content-hash comparison prevents writing unmutated runs to the lake.

---

## ADR-ING-003: SQLite Telemetry (`data/ingestion_metadata.db`)
* **Status:** Accepted
* **Context:** Pipeline runs require auditability and execution metrics without hosting a cloud monitoring agent or external relational database.
* **Decision:** Direct all fetch audit metrics, timing, row counts, and error stack traces to SQLite via [`ingestion/db_logger.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/db_logger.py).
* **Rationale:** SQLite provides zero-configuration, robust ACID logging embedded directly in the repository filesystem.

---

## ADR-ING-004: Declarative `metadata.json` Source Registry
* **Status:** Accepted
* **Context:** Ingestion scripts previously relied on hardcoded intervals or comments to document API schedules and freshness SLAs.
* **Decision:** Maintain a machine-readable `metadata.json` alongside each raw partition directory and validate them programmatically via [`ingestion/source_registry.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/source_registry.py).
* **Rationale:** Enables programmatic freshness auditing, automated health checks, and declarative pipeline orchestration.
