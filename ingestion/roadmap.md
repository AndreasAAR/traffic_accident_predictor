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
- [x] Polisen editorial article vehicle-type & road-user NLP extractor (`vehicle_types`, `has_heavy_vehicle`, `has_vulnerable_road_user`, `is_multi_vehicle_type`) with offline backfill (`enrich_cached_articles()`, 91.2% overall / 94.5% non-wildlife coverage — ADR-013).

## In Progress / Active
- [ ] Extend `ingestion/trafikanalys_fetcher.py` to ingest county-level multi-class fleet counts (heavy trucks, buses, motorcycles/mopeds, A-traktorer) alongside passenger cars (ADR-013 Pillar 1).
- [ ] Add exponential backoff retry wrapper for transient 502/503 HTTP responses from public APIs.

## Planned Improvements
- [ ] *(Optional Phase 7.5)* Evaluate Trafikverket Open API for live roadworks (*vägarbete*), traffic flow, and road-weather stations (VViS) once zero-API calendar/daylight pillars are validated.
- [ ] Automated file watcher for manual CSV drops in `data/raw_manual/` (e.g. STRADA trauma extracts).
- [ ] Direct Parquet writer option for Polisen events using DuckDB pyarrow conversion.
