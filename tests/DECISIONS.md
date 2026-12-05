# Test Subsystem Architectural Decisions (`tests/`)

## ADR-TST-001: Strict API Mocking (Zero Network Dependency)
* **Status:** Accepted
* **Context:** Running unit tests against live external endpoints (SMHI, Polisen, SCB) introduces flakiness due to network timeouts, rate limiting, and shifting live data.
* **Decision:** Mock all external HTTP calls using `unittest.mock` and pre-recorded static JSON fixtures.
* **Rationale:** Ensures tests run deterministically, instantly (<3s for full suite), and reliably offline in any developer or CI environment.

---

## ADR-TST-002: Automatic SQLite Test Run Auditing via `pytest_sessionfinish`
* **Status:** Accepted
* **Context:** Knowing when tests broke and having persistent failure history helps catch regressions without parsing raw terminal logs.
* **Decision:** Implement a session-level pytest hook in [`tests/conftest.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/conftest.py) logging summary statistics and failed node IDs directly to `data/ingestion_metadata.db:test_runs`.
* **Rationale:** Provides an embedded, zero-dependency test audit log accessible via [`tests/log_reporter.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/log_reporter.py).

---

## ADR-TST-003: Isolated Temporary Database Fixture (`isolated_metadata_db`)
* **Status:** Accepted
* **Context:** Tests verifying SQLite write operations risk polluting the production `data/ingestion_metadata.db` file.
* **Decision:** Provide an autouse pytest fixture that dynamically creates a temporary SQLite file per test session and patches the database path.
* **Rationale:** Guarantees total test isolation and prevents corrupting production ingestion lineage.
