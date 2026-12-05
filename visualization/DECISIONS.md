# Visualization & Decision-Support UI Architectural Decisions (`visualization/`)

## ADR-VIS-001: Standalone Folium HTML Map Export for GitHub Pages
* **Status:** Accepted
* **Context:** Technical portfolio projects often fail to impress recruiters because running them requires cloning the repo, installing dependencies, and spinning up a local server.
* **Decision:** Build a dedicated static exporter ([`visualization/export_static_map.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/visualization/README.md)) that builds `docs/index.html` with Folium/Leaflet.
* **Rationale:** Allows recruiters, emergency responders, and stakeholders to interact with live choropleths directly in their browser hosted free on GitHub Pages.

---

## ADR-VIS-002: Streamlit for Operational Exploration
* **Status:** Accepted
* **Context:** A full-stack React/Next.js frontend introduces node/npm toolchains and build friction for a lightweight Python analytics lakehouse.
* **Decision:** Implement the interactive interface using Streamlit (`visualization/app.py`).
* **Rationale:** Rapid development in pure Python, native integration with Pandas/DuckDB, and rich built-in widgets (timeline sliders, tabs, metric cards).

---

## ADR-VIS-003: 4-Tier Color Standard Aligned with Emergency Conventions
* **Status:** Accepted
* **Context:** Generic color gradients can be difficult to interpret quickly under emergency dispatch pressure.
* **Decision:** Adopt strict 4-tier traffic light semantics:
  * 🟢 Green: Low Risk ($<P_{50}$)
  * 🟡 Yellow: Moderate Risk ($P_{50}\text{--}P_{75}$)
  * 🟠 Orange: High Risk ($P_{75}\text{--}P_{90}$)
  * 🔴 Red: Severe Risk ($>P_{90}$)
* **Rationale:** Aligns with standard Swedish Civil Contingencies Agency (*MSB*) and *Polismyndigheten* warning levels.
