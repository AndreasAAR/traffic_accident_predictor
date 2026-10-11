# Visualization & Decision-Support UI (`visualization/`)

## 1. Overview & Purpose
This module houses the interactive front-end application and the static GitHub Pages map exporter. It translates model risk predictions into actionable geospatial intelligence for emergency services and recruiters.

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
