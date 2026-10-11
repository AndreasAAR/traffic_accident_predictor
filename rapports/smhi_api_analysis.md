# SMHI API Analysis for Weather Ingestion

This document provides an analysis of the **SMHI (Swedish Meteorological and Hydrological Institute) Open Data API** as it applies to building the data ingestion pipelines for the Weather & Traffic Incident Prediction project.

## 1. Meteorological Forecasts (MetFcst - pmp3g)

**Purpose:** Fetching the 7-day weather forecasts for specific geographic points to use as features for predictive modeling.

*   **API Endpoint:** `https://opendata-download-metfcst.smhi.se/api/category/pmp3g/version/2/geotype/point/lon/{longitude}/lat/{latitude}/data.json`
*   **Format:** JSON
*   **Update Frequency:** Updated multiple times per day. Forecasts span up to 10 days ahead (hourly for the first 48 hours, then in larger blocks).
*   **Key Parameters Provided:**
    *   `t`: Air temperature (Celsius)
    *   `ws`: Wind speed (m/s)
    *   `pmean`: Mean precipitation intensity (mm/h)
    *   `spp`: Percent of precipitation in solid form (e.g., snow/ice)
    *   `Wsymb2`: Weather symbol (Sunny, Cloudy, Snow, etc.)
    *   `vis`: Horizontal visibility (km)
    
**Ingestion Strategy for MetFcst:**
We cannot fetch "all of Sweden" in a single forecast call. Instead, we must provide specific coordinates. We should extract the centroid coordinates of each Swedish municipality (Kommun) or County (Län) from our SCB/Geospatial data, and loop through them to fetch local forecasts, saving them in a partitioned format (e.g., `data/smhi/forecasts/YYYY_MM_DD.json`).

---

## 2. Meteorological Observations (MetObs)

**Purpose:** Fetching historical and real-time ground truth weather observations from SMHI's physical weather stations to map past weather conditions to historical traffic accidents.

*   **API Architecture:** RESTful hierarchical API.
*   **Endpoint Structure:** `https://opendata-download-metobs.smhi.se/api/version/1.0/parameter/{parameter_id}/station/{station_id}/period/{period}/data.json`
*   **Available Periods:**
    *   `latest-hour`: Useful for real-time monitoring.
    *   `latest-day`: Useful for a daily batch cron job.
    *   `latest-months`: Good for filling recent gaps.
    *   `corrected-archive`: Crucial for our historical dataset (contains data older than 3 months, quality checked).
*   **Crucial Parameter IDs:**
    *   `1`: Air temperature (momentary)
    *   `4`: Wind speed
    *   `5`: Daily precipitation
    *   `8`: Snow depth
    
**Ingestion Strategy for MetObs:**
Unlike the forecast API, MetObs is based on specific physical stations. 
1.  **Station Discovery:** We must first call `.../parameter/1.json` to get a list of all active weather stations and their coordinates.
2.  **Historical Backfill:** We will write a one-off script to download the `corrected-archive` for the parameters we care about (Temp, Rain, Snow, Wind) for all stations.
3.  **Daily Cron Job:** We will write a daily fetcher (similar to our `polisen_fetcher.py`) that fetches `latest-day` for our target stations and appends the new readings to our historical store.

## Summary & Next Steps
Both endpoints are unauthenticated, free to use, and return structured JSON. 
To proceed with implementation, we should:
1.  Write a `smhi_forecast_fetcher.py` that iterates over a list of predefined Swedish coordinates (e.g. major cities or accident hotspots) and pulls the `pmp3g` forecast.
2.  Write a `smhi_obs_fetcher.py` that queries active weather stations and downloads the `latest-day` metrics to track ground truth weather.
