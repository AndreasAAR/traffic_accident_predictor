# Visualization & Decision-Support UI Code Map (`visualization/`)

## 1. File Catalog

| File Path | Role | Description |
| :--- | :--- | :--- |
| [`app.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/visualization/README.md) | Interactive Streamlit App | Full dashboard featuring 10-day timeline slider, choropleths, live Polisen dispatches, and SHAP explainability. |
| [`export_static_map.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/visualization/README.md) | Standalone HTML Map Exporter | Generates a single zero-dependency HTML file (`docs/index.html`) using Folium and Leaflet.js. |
| `data/sveriges-lan.geojson` | Spatial GeoJSON Asset | Official polygon boundary geometries for Sweden's 21 counties. |

---

## 2. Launch & Export Commands

```bash
# Launch interactive Streamlit dashboard
streamlit run visualization/app.py

# Export standalone HTML map for GitHub Pages
python visualization/export_static_map.py --output docs/index.html
```
