# Ingestion Subsystem Code Map & Symbol Index (`ingestion/`)

## 1. File & Component Inventory

| File Path | Role | Key Functions / Classes | Test Mapping |
| :--- | :--- | :--- | :--- |
| [`polisen_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/polisen_fetcher.py) | Live Polisen event polling | `fetch_and_save_events()`, strict ID deduplication | [`tests/test_polisen_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/test_polisen_fetcher.py) |
| [`polisen_article_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/polisen_article_fetcher.py) | Editorial article body scraper & domain/vehicle-type NLP extractor | `extract_vehicle_signals()`, `extract_article_payload()`, `fetch_and_save_articles()`, `enrich_cached_articles()`, `backfill_stored_event_articles()` | [`tests/test_polisen_article_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/test_polisen_article_fetcher.py) |
| [`polisen_summary_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/polisen_summary_fetcher.py) | Compatibility router for summary post unbundling | `process_summary_events()`, `scrape_all_stored_summaries()` | [`tests/test_polisen_summary_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/test_polisen_summary_fetcher.py) |
| [`smhi_forecast_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/smhi_forecast_fetcher.py) | SMHI `snow1g` point forecast ingestion | `fetch_point_forecast()`, `is_forecast_unchanged()`, `save_forecast_snapshot()` | [`tests/test_smhi_forecast_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/test_smhi_forecast_fetcher.py) |
| [`scb_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/scb_fetcher.py) | SCB demographic data fetcher | `fetch_county_population()`, `save_scb_data()` | [`tests/test_scb_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/test_scb_fetcher.py) |
| [`trafikanalys_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/trafikanalys_fetcher.py) | Vehicle fleet exposure data fetcher | `fetch_vehicle_exposure()`, `save_vehicle_data()` | Handled via SCB/Trafa mocks |
| [`viltolyckor_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/viltolyckor_fetcher.py) | NVR wildlife accident fetcher | `fetch_wildlife_accidents()`, `parse_nvr_feed()` | Unit tests with mock feeds |
| [`historical_accidents_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/historical_accidents_fetcher.py) | Police historical incident backfill | `fetch_historical_accidents()`, `standardize_records()` | [`tests/test_historical_accidents_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/test_historical_accidents_fetcher.py) |
| [`source_registry.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/source_registry.py) | Metadata SLA and freshness validator | `SourceMetadata`, `DataSourceRegistry`, `validate_all_sources()` | [`tests/test_source_registry.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/test_source_registry.py) |
| [`db_logger.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/db_logger.py) | SQLite ingestion audit layer | `DatabaseLogger`, `log_fetch_operation()`, `get_source_status()` | [`tests/test_historical_accidents_logging.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/test_historical_accidents_logging.py) |

---

## 2. CLI Execution Examples

```bash
# Check source freshness and contracts
python -m ingestion.source_registry

# Run manual fetch with SQLite audit
python ingestion/polisen_fetcher.py
python ingestion/smhi_forecast_fetcher.py
```
