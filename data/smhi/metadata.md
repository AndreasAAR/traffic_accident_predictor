# SMHI (Swedish Meteorological and Hydrological Institute) Metadata

## Source Details
*   **URLs:** 
    *   Forecasts (MetFcst): `https://opendata-download-metfcst.smhi.se/api/category/snow1g/version/1/` (the old `pmp3g` endpoint was shut down in March 2026)
    *   Observations (MetObs): `https://opendata-download-metobs.smhi.se/api/version/1.0/`
*   **Description:** Weather forecasts and historical observation metrics (temp, wind, precipitation).
*   **API Limits:** Unauthenticated. 

## Data Partitioning & Storage
*   **Forecast Format:** JSON (daily snapshot partitioned by `YYYY_MM_DD.json`). Overwritten if run multiple times a day to capture the latest prediction.
*   **Observation Format:** JSON/CSV (TBD, usually historical partitions).

## Expected Cron Schedule
*   **Forecast Frequency:** Daily at 06:00 AM (to prepare inference pipeline for the day).
*   **Check Freshness:** Run `SELECT * FROM fetch_logs WHERE source_name = 'SMHI MetFcst'`. If older than 24 hours, inference will run on stale weather predictions!
