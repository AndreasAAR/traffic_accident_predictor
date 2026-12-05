# Test Subsystem Code Map (`tests/`)

## 1. Test Modules & Component Inventory

| File Path | Role | Key Functions / Classes Tested |
| :--- | :--- | :--- |
| [`conftest.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/conftest.py) | Pytest Fixtures & Hooks | `isolated_metadata_db()`, `pytest_sessionfinish()` |
| [`log_reporter.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/log_reporter.py) | CLI Test Audit Reporter | `main()`, prints recent test runs from SQLite `test_runs` |
| [`test_polisen_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/test_polisen_fetcher.py) | Unit Tests | Validates deduplication, JSON saving, and Polisen API response parsing |
| [`test_smhi_forecast_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/test_smhi_forecast_fetcher.py) | Unit Tests | Tests `snow1g` v1 parsing, gzip output, and MD5 content-hash checking |
| [`test_scb_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/test_scb_fetcher.py) | Unit Tests | Tests SCB population fetcher parsing and normalization |
| [`test_historical_accidents_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/test_historical_accidents_fetcher.py) | Unit Tests | Validates historical police accident backfill logic |
| [`test_historical_accidents_logging.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/test_historical_accidents_logging.py) | Unit Tests | Verifies SQLite audit logging for accident ingestion |
| [`test_source_registry.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/test_source_registry.py) | Unit Tests | Asserts `metadata.json` freshness intervals and schedule schemas |
| [`test_geojson.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/test_geojson.py) | Unit Tests | Validates 21 county GeoJSON geometry and county code integrity |

---

## 2. Test Execution Commands

```bash
# Run all unit tests with automated SQLite audit
python -m pytest tests -q

# Inspect test history and failure node IDs
python -m tests.log_reporter --limit 5
```
