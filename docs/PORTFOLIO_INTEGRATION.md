# Portfolio Integration Guide: Swedish Regional Traffic Incident Predictor

> **Audience:** This document is authored specifically for the **developer** or **AI coding agent** working in the master portfolio repository (e.g. `username.github.io` or `master-portfolio`). It details how to discover, inspect, link, or embed this project seamlessly.
> **Strategic Positioning (ADR-013):** All-cause Swedish regional traffic incident risk forecaster across 21 counties combining 4 risk pillars (multi-class fleet exposure, Swedish mobility calendar, county-latitude daylight/twilight, and SMHI weather hazards) plus Polisen vehicle-type & severity profiling (`91.2%` coverage).

---

## 1. Repository Coordinates & Peeking Instructions

| Attribute | Coordinate / Value |
| :--- | :--- |
| **Repository Name** | `traffic_accident_predictor` |
| **Full Remote Git URL** | `https://github.com/AndreasAAR/traffic_accident_predictor` |
| **Clone with HTTPS** | `git clone https://github.com/AndreasAAR/traffic_accident_predictor.git` |
| **Local File Path** | `c:\Projects\Personal\weather_traffic_incident_prediction_sweden` |
| **Default Branch** | `main` |
| **GitHub Pages Live Demo** | `https://andreasaar.github.io/traffic_accident_predictor/` |
| **Pre-Rendered Showcase HTML** | [`docs/index.html`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/docs/index.html) |
| **Machine-Readable Manifest** | [`docs/manifest.json`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/docs/manifest.json) |

### How the Portfolio Agent Can "Peek" at This Code
If your portfolio agent needs to inspect source code, file structures, or commit logs:

#### Option 1: Direct Local Inspection (Recommended if on the same machine)
```bash
# Simply inspect or read files directly from:
cd c:\Projects\Personal\weather_traffic_incident_prediction_sweden

# Fast symbol and architecture maps:
cat specs/ARCHITECTURE.md
cat specs/CODEMAP.md
cat specs/DECISIONS.md
```

#### Option 2: Shallow Git Clone or Peeking
```bash
# Clone only the top commit without history for rapid inspection
git clone --depth 1 https://github.com/AndreasAAR/traffic_accident_predictor.git temp-peek/
```

#### Option 3: Zero-Clone GitHub API / Raw CDN
You can fetch the live project metadata or code via HTTPS without downloading the full repository:
```bash
# Fetch latest manifest contract
curl -s https://raw.githubusercontent.com/AndreasAAR/traffic_accident_predictor/main/docs/manifest.json

# Fetch live GitHub Pages showcase
curl -s https://andreasaar.github.io/traffic_accident_predictor/manifest.json
```

---

## 2. Standardized Artifact Contract

This repository follows the **Decoupled Headless Micro-Frontend Showcase** pattern. Every time inference or transformations are run, the following production-ready artifacts are committed to `docs/`:

### A. `docs/manifest.json` (Machine-Readable Contract)
Standardized JSON exposing real-time metrics, tech stack tags, deviance benchmarks, and forecast summaries. Your master portfolio can parse this file during its build step (or at runtime) to render dynamic project cards with live badges:

```json
{
  "schema_version": "1.0.0",
  "id": "traffic-accident-predictor",
  "title": "Swedish Regional Traffic Incident Risk & Weather Forecast Lakehouse",
  "short_name": "Traffic Risk Forecaster",
  "tagline": "Predictive decision-support lakehouse forecasting 10-day Swedish traffic incident risk from SMHI meteorological open data.",
  "category": "Data Engineering & Machine Learning",
  "domain": "Public Safety, Meteorology & Emergency Logistics",
  "coordinates": {
    "git_remote": "https://github.com/AndreasAAR/traffic_accident_predictor",
    "github_pages_demo": "https://andreasaar.github.io/traffic_accident_predictor/",
    "embed_html_path": "docs/index.html",
    "manifest_path": "docs/manifest.json"
  },
  "tech_stack": [
    "DuckDB", "dbt-duckdb", "LightGBM", "Poisson Loss",
    "Exposure Offsets", "Leaflet.js", "Streamlit", "Python 3.11", "GitHub Pages"
  ],
  "metrics": {
    "model_family": "LightGBM Poisson Regressor",
    "evaluation_metric": "Poisson Deviance",
    "test_deviance": 0.5042,
    "rmse": 0.2608,
    "counties_covered": 21,
    "forecast_horizon_days": 11,
    "historical_baseline_years": 19,
    "anti_leakage_layers": 4,
    "automated_test_count": 50,
    "synthetic_data": false
  }
}
```

### B. `docs/index.html` (Standalone Micro-Frontend)
A responsive, high-performance static web application built with vanilla JS and Leaflet.js:
* **Interactive 10-Day Scrubber:** Pill selector allowing recruiters to click across all forecast dates in real time.
* **Live Executive KPI Cards:** Dispatches Sweden Total, Elevated Risk Counties (> P75), Halka (freeze-thaw) alerts, and deviation vs 19-year STRADA monthly baseline.
* **Interactive Sweden Choropleth:** 21 county polygons styled by risk tier with hover tooltips and detail popups (weather, rain/snow, wind gusts, relative risk).
* **Collapsible Architecture Drawer:** Full technical breakdown of Poisson count formulation, log-exposure offsets, 4-layer anti-leakage defense, and DuckDB pipeline.
* **Zero Backend Required:** 100% client-side execution, compatible with GitHub Pages CDN and iframe embedding.

---

## 3. Recommended Integration Patterns for the Master Portfolio

### Pattern 1: Card + Modal Iframe (Gold Standard for Recruiters)
Render a sleek project card on your portfolio. When the user clicks "View Interactive Forecaster", open a responsive modal containing the iframe:

```html
<!-- Project Card in Master Portfolio -->
<div class="project-card">
  <div class="card-badges">
    <span class="badge badge-live">Live 10-Day Forecast</span>
    <span class="badge">LightGBM Deviance: 0.504</span>
    <span class="badge">DuckDB + dbt</span>
  </div>
  <h3>Swedish Traffic Incident Risk Lakehouse</h3>
  <p>
    End-to-end data lakehouse predicting regional emergency dispatch probabilities across all 21 Swedish counties using SMHI meteorological forecasts and Poisson regression with exposure offsets.
  </p>
  <div class="tech-tags">
    <span>DuckDB</span><span>dbt</span><span>LightGBM</span><span>Poisson Regression</span><span>Leaflet.js</span>
  </div>
  <div class="card-links">
    <button onclick="openForecasterModal()" class="btn btn-primary">Open Interactive Forecaster ↗</button>
    <a href="https://github.com/AndreasAAR/traffic_accident_predictor" target="_blank" class="btn btn-outline">Peek GitHub Code</a>
  </div>
</div>

<!-- Modal Viewer -->
<div id="forecasterModal" class="modal" style="display:none;">
  <div class="modal-content">
    <div class="modal-header">
      <h4>🇸🇪 Live Forecast Showcase</h4>
      <button onclick="closeForecasterModal()">✕</button>
    </div>
    <iframe
      src="https://andreasaar.github.io/traffic_accident_predictor/"
      width="100%"
      height="820px"
      frameborder="0"
      allowfullscreen>
    </iframe>
  </div>
</div>
```

---

### Pattern 2: Dynamic Build-Time Ingestion (Astro / Next.js / 11ty / Vite)
If your master portfolio uses a static site generator (e.g., Astro, Next.js, Nuxt, or Vite), fetch `manifest.json` during the build to populate project grids automatically:

```javascript
// Example in Astro / Next.js data fetching
export async function getTrafficPredictorMetadata() {
  const res = await fetch("https://andreasaar.github.io/traffic_accident_predictor/manifest.json");
  if (!res.ok) {
    throw new Error("Failed to fetch project manifest");
  }
  return await res.json();
}
```

---

### Pattern 3: Git Submodule Embedding (Decoupled Multi-Repo)
If you want to host all project static pages directly under your master domain (e.g., `https://username.github.io/projects/traffic-predictor/`):

```bash
# In your master portfolio repository root:
git submodule add https://github.com/AndreasAAR/traffic_accident_predictor.git submodules/traffic-predictor

# In your build script (package.json or Makefile), copy the docs/ folder:
cp -r submodules/traffic-predictor/docs/ public/projects/traffic-predictor/
```

---

## 4. Key Talking Points to Highlight for Recruiters & Hiring Managers

When featuring this project on your portfolio, emphasize these architectural and engineering highlights:

1. **Production Mathematical Rigor (Poisson Count Loss vs MSE):**
   * *Talking Point:* Discrete traffic collisions cannot be negative and exhibit strong right-skewed variance. Standard Linear Regression / MSE violates these assumptions.
   * *Solution:* Implemented LightGBM with Poisson objective ($\log(\mu_i) = \mathbf{x}_i^\top \boldsymbol{\beta} + \log(\text{exposure}_i)$), normalizing by population and road density to isolate true meteorological hazard. Achieved a clean **Poisson deviance of 0.5042** and RMSE of **0.2608**.

2. **4-Layer Anti-Leakage Defense:**
   * *Talking Point:* Preventing synthetic accuracy inflation.
   * *Solution:* Enforced strict chronological train/test splits, lagged weather forecasts (PMP3g 24h lead horizon), census-based exposure normalization, and separation of STRADA macro casualty counts to prevent tree split shadowing.

3. **Zero-Daemon Modern Lakehouse (DuckDB + dbt):**
   * *Talking Point:* Demonstrating high-velocity analytical engineering without costly 24/7 cloud server bills.
   * *Solution:* In-process DuckDB engine orchestrated with `dbt-duckdb`, managing bronze/raw Parquet lakes, silver spatial transformations, and gold feature stores locally.

4. **19-Year Official STRADA Macro Baseline (2007–2025):**
   * *Talking Point:* Long-term ground-truth validation.
   * *Solution:* Ingested 4,788 monthly historical records from Transportstyrelsen / Trafikanalys to provide an empirical relative risk ratio ($\hat{y} / y_{\text{base}}$).

5. **Strict Test-Driven Discipline (TDD):**
   * *Talking Point:* Automated SQLite audit ledger.
   * *Solution:* 50/50 unit tests automatically recorded in `data/ingestion_metadata.db` on every run (`python -m tests.log_reporter`).

---

## 5. Contact & Repository Lead
* **Author / Maintainer:** Andreas (`AndreasAAR`)
* **GitHub Repository:** [AndreasAAR/traffic_accident_predictor](https://github.com/AndreasAAR/traffic_accident_predictor)
* **Live Demo:** [andreasaar.github.io/traffic_accident_predictor](https://andreasaar.github.io/traffic_accident_predictor/)
