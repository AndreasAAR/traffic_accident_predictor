# Visualization & Decision-Support UI (`visualization/`)

## 1. Overview & Purpose
This module houses the interactive front-end application and the static GitHub Pages map exporter. It translates model risk predictions into actionable geospatial intelligence for emergency services and recruiters.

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
* **Recruiter Showcase:** Uses **Folium / Leaflet.js** to generate a standalone `index.html` file embedding the GeoJSON county boundaries, risk color tiers, and popup risk statistics.
* **GitHub Pages Integration:** Hosted directly on GitHub Pages so viewers can click and explore the map in their browser with zero installation or runtime requirements.
* **Export Command:**
  ```bash
  python visualization/export_static_map.py --output docs/index.html
  ```
