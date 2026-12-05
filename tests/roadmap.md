# Test Subsystem Roadmap (`tests/`)

## Completed Milestones
- [x] Implemented unit test suite for Polisen sliding-window fetcher and event deduplication.
- [x] Implemented unit test suite for SMHI `snow1g` v1 point forecast fetcher with gzip & hash validation.
- [x] Implemented unit test suite for SCB population fetcher and normalization.
- [x] Implemented unit test suite for historical police accidents backfill.
- [x] Built automated SQLite test auditing hook (`pytest_sessionfinish`) logging into `data/ingestion_metadata.db`.
- [x] Built CLI test history reporter ([`tests/log_reporter.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/log_reporter.py)).
- [x] Implemented GeoJSON 21-county geometry validation test ([`tests/test_geojson.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/test_geojson.py)).

## In Progress / Active
- [ ] Add unit tests for dbt execution runner validating DuckDB staging models.
- [ ] Add unit tests for `models/feature_store.py` matrix generation and exposure offset calculation.

## Planned Improvements
- [ ] Add unit tests for `models/leakage_sentinel.py` asserting that models with $>65\%$ SHAP attribution trigger an intentional failure.
- [ ] Add unit tests for `visualization/export_static_map.py` verifying HTML output generation.
