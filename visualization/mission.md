# Visualization & Decision-Support UI Mission & Scope (`visualization/`)

## 1. Mission Statement
The **Visualization & Decision-Support Subsystem** translates complex machine learning predictions, road hazard indices, and meteorological forecasts into intuitive, visually compelling, and actionable geospatial interfaces. It serves both emergency management coordinators (*Räddningstjänsten*, *Polismyndigheten*, *Ambulans*) and technical recruiters/stakeholders.

---

## 2. Core Objectives
1. **Interactive Operational Decision Support:** Provide a rich Streamlit application ([`visualization/app.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/visualization/README.md)) featuring a 10-day forward timeline slider, county choropleths, live police dispatch feeds, and local weather telemetry.
2. **Zero-Dependency Static Showcase:** Export a standalone, lightweight HTML/Leaflet map ([`visualization/export_static_map.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/visualization/README.md)) deployable on GitHub Pages without server or database dependencies.
3. **Harmonized Risk Semantics:** Maintain a consistent 4-tier color language (🟢 Low, 🟡 Moderate, 🟠 High, 🔴 Severe) calibrated to each county's empirical percentiles.
4. **Geospatial Integrity:** Accurately project Sweden's 21 county boundaries using GeoJSON geometry joined with county centroid risk attributes.
5. **Stakeholder Transparency:** Display clear actuals vs. predictions scoreboards and SHAP attribution breakdowns for every county.

---

## 3. Boundary & Non-Goals
* **In Scope:** Streamlit dashboard, Folium/Leaflet static HTML map export, GeoJSON choropleth joining, UI interaction controls.
* **Out of Scope:** Model training (handled by [`models/`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/models/README.md)) and raw API ingestion (handled by [`ingestion/`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/README.md)).
