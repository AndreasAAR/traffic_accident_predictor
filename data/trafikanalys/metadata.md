# Trafikanalys & Vehicle Statistics Metadata

## Source Details
*   **URLs:** 
    *   Trafikanalys STRADA Historical Reports: `https://www.trafa.se/vagtrafik/vagtrafikskador/`
    *   SCB/Trafikanalys Registered Passenger Cars: `https://api.scb.se/OV0104/v1/doris/sv/ssd/TK/TK1001/TK1001A/PersBilarA`
*   **Description:** Official road traffic accident statistics (fatal, severe, and light injuries by county and month) and registered passenger vehicles in traffic (`PersBilarA`) across Sweden's 21 counties.
*   **Purpose:** 
    1. Ground truth baseline for Macro Monthly Incident Models (STRADA).
    2. Vehicle exposure denominator for normalizing incident risk per 10k vehicles.

## Data Partitioning & Storage
*   **Format:** JSON (processed tables) & Excel/CSV (STRADA yearly reports).
*   **Key Files:**
    *   `scb_vehicles_by_county.json`: 21-county registered car counts.
    *   `historical_accidents_baseline.json`: Total multi-year historical county accident baselines.
    *   `Lan_Manad_*.json`: Monthly county accident distributions.
*   **Deduplication:** Overwrites vehicle and baseline files on fetch; historical annual reports are immutable snapshots.

## Expected Cron Schedule
*   **Frequency:** Yearly for vehicle registrations (updates each spring).
*   **Check Freshness:** Run `SELECT * FROM fetch_logs WHERE source_name LIKE '%Trafikanalys%'`.
