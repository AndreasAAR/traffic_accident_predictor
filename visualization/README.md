# Visualization & Decision-Support UI (`visualization/`)

## 1. Overview & Purpose
This module houses the interactive front-end application and the static GitHub Pages map exporter. It translates all-cause regional risk predictions (decomposed across calendar/daylight baseline and weather hazards — see **ADR-013**) and Polisen vehicle-type/severity profiles into actionable geospatial intelligence for emergency services and recruiters.

## Module Documentation Hub
* [`visualization/mission.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/visualization/mission.md) — Scope, UI mission, and decision-support goals.
* [`visualization/ARCHITECTURE.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/visualization/ARCHITECTURE.md) — Dual-mode presentation architecture, GeoJSON choropleth joining.
* [`visualization/CODEMAP.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/visualization/CODEMAP.md) — UI scripts, static exporter, and GeoJSON assets.
* [`visualization/DECISIONS.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/visualization/DECISIONS.md) — Architectural decisions (Folium export for recruiters, Streamlit for simulation).
* [`visualization/roadmap.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/visualization/roadmap.md) — UI implementation milestones and interactive map features.

---

## 2. Modes of Presentation

### A. Interactive Streamlit Dashboard (`app.py`)
* **Live Features:** Forward-looking 10-day timeline slider, interactive Sweden choropleth divided into 21 counties, real-time live feed of current Polisen accident alerts, and clickable city markers with weather telemetry (temperature, road ice risk, snowfall rate).
* **Launch Command:**
  ```bash
  streamlit run visualization/app.py
  ```

### B. Zero-Dependency Static HTML Export (`export_static_map.py`)
* **Editorial Showcase & Portfolio Embed:** Generates standalone [`docs/index.html`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/docs/index.html) and [`docs/manifest.json`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/docs/manifest.json) aligned with the `MyWebpage` Pokédex design tokens, automatic OS light/night mode (`CartoDB Positron` / `Dark Matter`), `?embed=1` iframe support, a 10-day weather-effect percentage view, and a Forecast vs. Actual Track Record view.
* **GitHub Pages Integration:** Hosted directly on GitHub Pages so viewers can click and explore the map in their browser with zero installation or runtime requirements.
* **Export Command:**
  ```bash
  python -m visualization.export_static_map --output docs/index.html
  ```
