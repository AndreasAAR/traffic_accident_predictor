# Visualization & Decision-Support UI Roadmap (`visualization/`)

## Completed Milestones
- [x] Defined dual-mode UI architecture (interactive Streamlit app + static Folium export).
- [x] Acquired official Swedish 21 County boundary GeoJSON dataset (`data/sveriges-lan.geojson`).
- [x] Defined 4-tier risk color conventions matching MSB/Polisen alert levels.

- [x] Implemented [`visualization/app.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/visualization/app.py) Streamlit dashboard:
  - 10-day forward timeline slider.
  * Interactive county choropleth.
  * Live Polisen sliding-window feed tab.
  * Detailed county risk inspection view with weather telemetry.
- [x] Implemented [`visualization/export_static_map.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/visualization/export_static_map.py) generating `docs/index.html`.
- [x] Added unit tests in [`tests/test_visualization.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/test_visualization.py).

## Planned Improvements
- [ ] **Static UI Duplication & Multi-Project Web Adapter:**
  - Duplicate the dual-tab Streamlit interface (`app.py`) into a standalone, zero-dependency static Single-Page Application (SPA) in `docs/index.html`.
  - Feature client-side Vanilla JS interactive date slider, Folium/Leaflet risk choropleth, summary KPI metric cards, and Chart.js multi-year casualty trends.
  - Implement a `docs/manifest.json` metadata specification exposing project summary, live model KPIs, artifact links, and embed endpoints so an external portfolio repository (`username.github.io`) can consume and host this project dynamically.
- [ ] Embed Tree SHAP waterfall plot component for county-level risk factor explanations.
- [ ] Add actuals vs. predictions monthly scoreboard widget for recruiter transparency.
- [ ] Configure GitHub Actions workflow to auto-export and deploy `docs/index.html` and `manifest.json` on git push.
