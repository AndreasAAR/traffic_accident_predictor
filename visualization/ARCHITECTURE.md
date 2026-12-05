# Visualization & Decision-Support UI Architecture (`visualization/`)

## 1. Dual-Mode Presentation Architecture

The visualization layer is architected into two complementary delivery modes:

```
                  ┌────────────────────────────────────────┐
                  │ Predicted Risk Payloads & DuckDB Marts │
                  └───────────────────┬────────────────────┘
                                      │
                     ┌────────────────┴────────────────┐
                     ▼                                 ▼
      ┌─────────────────────────────┐   ┌─────────────────────────────┐
      │ Mode A: Dynamic Streamlit   │   │ Mode B: Standalone HTML Map │
      │ (`visualization/app.py`)    │   │ (`export_static_map.py`)    │
      ├─────────────────────────────┤   ├─────────────────────────────┤
      │ • 10-day timeline slider    │   │ • Zero-dependency Leaflet   │
      │ • Live Polisen alerts feed  │   │ • Embeds GeoJSON & Popups   │
      │ • Centroid weather popups   │   │ • Hosted on GitHub Pages    │
      │ • SHAP attribution charts   │   │ • 0 MB compute hosting      │
      └─────────────────────────────┘   └─────────────────────────────┘
```

---

## 2. Geospatial Joining & Map Rendering

1. **Geometry Base:**
   * Sweden 21 County GeoJSON (`data/sveriges-lan.geojson`).
   * County boundaries match official SCB county codes (`01` through `25`).

2. **Attribute Joining:**
   * Risk metrics ($\hat{y}_{i,t}$, risk tier, road ice index, freezing transition) from `data/predictions/` are joined to the GeoJSON properties on `county_code`.

3. **Choropleth Color Scale:**
   * 🟢 Low Risk (`#2ecc71`): $\hat{y} \le P_{50}$
   * 🟡 Moderate Risk (`#f1c40f`): $P_{50} < \hat{y} \le P_{75}$
   * 🟠 High Risk (`#e67e22`): $P_{75} < \hat{y} \le P_{90}$
   * 🔴 Severe Risk (`#e74c3c`): $\hat{y} > P_{90}$

---

## 3. Serving & Resource Footprint

* **Streamlit App:** Consumes ~80 MB RAM while running locally; connects in read-only mode to DuckDB or reads lightweight prediction JSON files.
* **Static Export (`docs/index.html`):** 100% client-side HTML/JS rendering with zero ongoing backend server process.
