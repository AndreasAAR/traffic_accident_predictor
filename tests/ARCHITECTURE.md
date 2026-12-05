# Test Subsystem Architecture (`tests/`)

## 1. Test Harness Architecture

The test architecture ensures zero test pollution, deterministic API mocking, and automatic audit telemetry:

```
                  ┌────────────────────────────────────────┐
                  │          `python -m pytest`            │
                  └───────────────────┬────────────────────┘
                                      │
                                      ▼
                  ┌────────────────────────────────────────┐
                  │     Fixtures (`tests/conftest.py`)     │
                  │  - Temporary isolated SQLite db        │
                  │  - Mocked HTTP requests (requests.get) │
                  └───────────────────┬────────────────────┘
                                      │
                                      ▼
                  ┌────────────────────────────────────────┐
                  │             Test Modules               │
                  │  test_polisen, test_smhi, test_scb...  │
                  └───────────────────┬────────────────────┘
                                      │
                                      ▼
                  ┌────────────────────────────────────────┐
                  │    Hook: `pytest_sessionfinish`        │
                  │  Writes session metrics to SQLite:     │
                  │  `data/ingestion_metadata.db:test_runs`│
                  └───────────────────┬────────────────────┘
                                      │
                                      ▼
                  ┌────────────────────────────────────────┐
                  │ `python -m tests.log_reporter` (Audit) │
                  └────────────────────────────────────────┘
```

---

## 2. Key Architectural Guarantees

1. **Isolation Guarantee (`isolated_metadata_db`):**
   * Creates a dedicated temporary SQLite file (`test_ingestion_metadata_<uuid>.db`) for the test execution, guaranteeing test operations never overwrite production `fetch_logs` or `source_configs`.

2. **Automated Audit Telemetry (`test_runs` table):**
   * Schema: `(id, timestamp, duration_sec, total_tests, passed, failed, skipped, error_count, failed_node_ids)`.
   * Automatically commits session statistics even if tests fail.

3. **Determinism:**
   * All external endpoints are mocked with fixture payloads matching exact production JSON/XML responses.
