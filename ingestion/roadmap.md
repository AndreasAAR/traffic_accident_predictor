# Ingestion Subsystem Roadmap (`ingestion/`)

## Completed Milestones
- [x] Polisen live REST API fetcher with sliding-window incident ID deduplication ([`ingestion/polisen_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/polisen_fetcher.py)).
- [x] SMHI `snow1g` v1 point forecast fetcher with `.json.gz` compression and MD5 content-hash deduplication ([`ingestion/smhi_forecast_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/smhi_forecast_fetcher.py)).
- [x] SCB population ingestion pipeline by county ([`ingestion/scb_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/scb_fetcher.py)).
- [x] Trafikanalys registered passenger vehicles exposure pipeline ([`ingestion/trafikanalys_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/trafikanalys_fetcher.py)).
- [x] Nationella Viltolycksrådet (NVR) wildlife incident ingestion pipeline ([`ingestion/viltolyckor_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/viltolyckor_fetcher.py)).
- [x] Historical police accident backfill fetcher ([`ingestion/historical_accidents_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/historical_accidents_fetcher.py)).
- [x] Declarative source contract registry and freshness SLA validator ([`ingestion/source_registry.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/source_registry.py)).
- [x] SQLite operational telemetry logger ([`ingestion/db_logger.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/db_logger.py)).

## In Progress / Active
- [ ] Evaluate Trafikverket road weather sensor network (VViS) for surface temperature validation.
- [ ] Add exponential backoff retry wrapper for transient 502/503 HTTP responses from public APIs.

## Planned Improvements
- [ ] Automated file watcher for manual CSV drops in `data/raw_manual/` (e.g. STRADA trauma extracts).
- [ ] Direct Parquet writer option for Polisen events using DuckDB pyarrow conversion.
