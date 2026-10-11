# SCB (Statistics Sweden) Metadata

## Source Details
*   **URL:** `https://api.scb.se/OV0104/v1/doris/`
*   **Description:** Official population and demographic data, specifically regional population counts and age distributions. Used for risk weighting and normalization.
*   **API Limits:** REST API accepting POST JSON queries. Unauthenticated but rate-limited (max 30 requests per 10 seconds, 100k cells per request).

## Data Partitioning & Storage
*   **Format:** JSON
*   **Partitioning:** Domain-specific single files (e.g., `scb_population_by_county.json`).
*   **Deduplication:** Overwrites the domain file on each fetch since SCB aggregates are static yearly statistics.

## Expected Cron Schedule
*   **Frequency:** Yearly (SCB demographic data usually updates in February/March for the previous year).
