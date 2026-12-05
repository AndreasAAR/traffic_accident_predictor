# Test Subsystem Mission & Scope (`tests/`)

## 1. Mission Statement
The **Test Subsystem** enforces strict Test-Driven Development (TDD), pipeline idempotency, schema contract adherence, and regression prevention across the lakehouse. It operates with zero live network calls and records all test session results into an automated SQLite audit log.

---

## 2. Core Objectives
1. **Offline Independence:** Execute all unit and integration tests locally without external internet connectivity by mocking external APIs (Polisen, SMHI, SCB, Trafa).
2. **Automated Test Auditing:** Intercept pytest lifecycle events via `pytest_sessionfinish` in [`tests/conftest.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/conftest.py) to log test runs, durations, failures, and node IDs to `data/ingestion_metadata.db`.
3. **Database Isolation:** Inject temporary, isolated SQLite database fixtures into every test run, preventing test executions from polluting production metadata.
4. **Fast Feedback Loop:** Run the complete test suite in under 3 seconds to encourage continuous local execution during development.
5. **CLI Test Reporting:** Provide an instant query tool ([`tests/log_reporter.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/log_reporter.py)) for inspecting recent test runs and failure history.

---

## 3. Boundary & Non-Goals
* **In Scope:** Unit tests, integration tests, mock fixtures, SQLite test run telemetry, and test reporting CLI.
* **Out of Scope:** Production data ingestion (handled by [`ingestion/`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/README.md)).
