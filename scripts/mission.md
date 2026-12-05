# Automation & Orchestration Subsystem Mission & Scope (`scripts/`)

## 1. Mission Statement
The **Automation & Orchestration Subsystem** manages the automated execution lifecycle of the lakehouse without running heavy 24/7 background servers. It leverages native OS schedulers (Windows Task Scheduler / WSL / cron) to invoke sequential pipeline runs, handle missing-day catch-up, and enforce strict execution idempotency.

---

## 2. Core Objectives
1. **Zero Idle Overhead:** Replace 24/7 resident daemons (Airflow, Celery) with short-lived CLI tasks triggered by the OS, consuming 0 MB RAM when idle.
2. **Sequential DAG Execution:** Coordinate ingestion, dbt modeling, model inference, and ground-truth validation in strict dependency order via [`scripts/run_daily_pipeline.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/scripts/README.md).
3. **Resilient Catch-Up:** Automatically detect missed runs (e.g. laptop asleep or powered off) and backfill missing ground-truth evaluations in chronological order.
4. **Declarative Task Configuration:** Provide reusable PowerShell deployment scripts for seamless task registration with `StartWhenAvailable` and battery tolerance flags.
5. **Fail-Fast Error Handling:** Halt downstream pipeline steps upon upstream failures while recording comprehensive error logs into `data/ingestion_metadata.db`.

---

## 3. Boundary & Non-Goals
* **In Scope:** OS scheduler setup scripts (PowerShell), daily pipeline runner script, catch-up orchestration, retry logic.
* **Out of Scope:** SQL transformation logic (handled by [`dbt_project/`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/dbt_project/README.md)) and API parsing (handled by [`ingestion/`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/README.md)).
