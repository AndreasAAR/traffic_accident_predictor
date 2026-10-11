# Nationella Viltolycksrådet (NVR) Metadata

## Source Details
*   **URL:** `https://statistik.viltolycka.se/statistik/excelrapport/`
*   **Description:** Raw data export of all reported wildlife accidents in Sweden. Contains coordinates, animal type, and time.
*   **API Limits:** Unauthenticated ASP.NET WebForms page. Requires simulating a POST request with specific ViewState tokens and `ctl01$ctl11$lstYears` payload to download CSVs.

## Data Partitioning & Storage
*   **Format:** CSV (Semicolon-separated, typically ISO-8859-1/Latin-1 encoding due to Swedish Excel format).
*   **Partitioning:** Yearly (`Radata_YYYY.csv`).
*   **Deduplication:** Since each year's file is re-downloaded as a complete snapshot for that year, there is no row-level delta deduplication needed during fetch. The entire year's CSV is overwritten.

## Expected Cron Schedule
*   **Frequency:** Weekly or Monthly (data is updated daily on the site, but a weekly sync is sufficient for historical modeling).
*   **Check Freshness:** Run `SELECT * FROM fetch_logs WHERE source_name = 'Viltolyckor'`.
