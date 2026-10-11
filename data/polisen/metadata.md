# Polisen Events Metadata

## Source Details
*   **URL:** `https://polisen.se/api/events`
*   **Description:** Live feed of recent traffic incidents and police events in Sweden.
*   **API Limits:** Unauthenticated, returns a snapshot of the ~500 most recent events. No long-term historical backfill available via this endpoint.

## Data Partitioning & Storage
*   **Format:** JSON
*   **Partitioning:** Split by month (`polisen_events_YYYY_MM.json`).
*   **Deduplication:** Events are strictly deduplicated based on the `"id"` field. The fetcher script cross-references incoming IDs against existing IDs in the current month's file.

## Expected Cron Schedule
*   **Frequency:** Daily at 10:00 AM (configured via Windows Task Scheduler).
*   **Check Freshness:** Run `SELECT * FROM fetch_logs WHERE source_name = 'Polisen API'` in the `data/ingestion_metadata.db`. If the latest timestamp is > 24 hours old, the scheduled task may have failed.
