# Webpage & Portfolio Briefing: Swedish Traffic Incident Risk Lakehouse

> **Purpose:** This document is authored for the **webpage / portfolio repository** (and its AI coding agent). It provides a complete orientation on the project's **goal**, **current technical state**, **deployment instructions** on GitHub Pages, and **integration patterns** for embedding or showcasing this project within a multi-project website.

---

## 1. Project Goal & Executive Overview

### The Mission
The **Swedish Regional Traffic Incident Predictor** (`AndreasAAR/traffic_accident_predictor`) is an end-to-end analytical data platform designed as a decision-support prototype for Swedish emergency services (*Räddningstjänsten*, *Polisen*, *Ambulans*) and commercial logistics fleet managers.

Per **ADR-013 (All-Cause Pivot)**, it predicts **regional traffic incident dispatches and county-normalized risk levels across all 21 Swedish counties up to 10 days in advance**, combining four risk pillars — **Multi-Class Fleet Exposure**, **Swedish Mobility & Calendar Dynamics**, **County-Latitude Daylight & Twilight**, and **SMHI Meteorological Hazards** — enriched with full-article Polisen **vehicle-type & severity profiling** (91.2% overall / 94.5% non-wildlife coverage).

### The Core Engineering & Data Science Problem
* **The Challenge:** Extreme Scandinavian weather events—such as sudden freezing rain, zero-degree "halka" (freeze-thaw black ice transitions), and snow squalls—cause non-linear surges in road accidents and strain emergency response capacity.
* **Why Standard ML Fails:** Traffic collisions are **non-negative, right-skewed discrete count variables**. Traditional Ordinary Least Squares (MSE) linear models predict negative accidents and assume uniform error variance, severely distorting risk estimates.
* **Our Solution:** A **LightGBM Poisson Regressor** incorporating population and road network exposure offsets ($\log(\text{exposure})$). This formulation predicts hazard density per unit of traffic exposure rather than raw demographic size, achieving a verified **Poisson deviance of 0.5042** and **RMSE of 0.2608**.
* **Zero Synthetic Data:** 100% powered by verified Swedish open data feeds (SMHI, Polisen, SCB, Trafikanalys). Zero mock numbers or hardcoded incident data.

---

## 2. "What's Going On" Under the Hood (Current Status & Architecture)

| Component | Technology | Current Status |
| :--- | :--- | :--- |
| **Ingestion Pipeline** | Python 3.11, `urllib3`, gzip | Idempotent daily/hourly fetchers for SMHI `snow1g` point forecasts, Polisen live dispatches, and SCB population. |
| **Lakehouse Database** | **DuckDB** + **`dbt-duckdb`** | In-process columnar engine reading local Parquet/JSON partitions. 12 dbt models (Staging $\rightarrow$ Intermediate $\rightarrow$ Marts) all passing. |
| **Historical Baseline** | STRADA / Trafikanalys | 19-year continuous monthly official casualty records (2007–2025+, 4,788 county-months) providing a macro reference rate ($\hat{y} / y_{\text{base}}$). |
| **Predictive Modeling** | LightGBM Poisson + Exposure Offsets | 10-day forward inference across 21 counties, walk-forward time-series validation, and empirical risk percentiles ($P_{50}, P_{75}, P_{90}$). |
| **Anti-Leakage Protocol** | 4-Layer Defense | Strict chronological splits, lagged weather forecasts (no post-incident leakage), static census offsets, and STRADA feature separation. |
| **Automated Testing** | Pytest + SQLite Audit Ledger | **51/51 automated unit tests passing** (audited in `data/ingestion_metadata.db`). |
| **Public Showcase** | Vanilla JS + Leaflet.js | Pre-rendered static Single-Page Application (SPA) in `docs/index.html` with zero backend requirements. |

---

## 3. How to Deploy This Project on GitHub Pages

The project is structured to run **100% serverless** on GitHub Pages free CDN hosting. All dynamic interactions (10-day date timeline scrubbing, KPI updates, county popups) are handled client-side in the browser.

### Files Required for Deployment (Already Present in `docs/`)
1. [`docs/index.html`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/docs/index.html): The complete Executive Showcase application (Leaflet choropleth, timeline scrubber, dynamic KPI cards, collapsible architecture drawer).
2. [`docs/manifest.json`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/docs/manifest.json): Machine-readable project contract with live metrics and coordinates.
3. [`docs/.nojekyll`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/docs/.nojekyll): Prevents GitHub Pages from running Jekyll transformations, ensuring raw assets load without interference.

### One-Time Setup in GitHub Repository Settings (Takes ~30 Seconds)
To publish this showcase to the web under this repository:

1. Open your browser and navigate to:
   `https://github.com/AndreasAAR/traffic_accident_predictor/settings/pages`
2. Under the **"Build and deployment"** section:
   * **Source:** Select **`Deploy from a branch`**
   * **Branch:** Select **`main`**
   * **Folder:** Select **`/docs`** (Do NOT select `/ (root)`)
3. Click **Save**.
4. GitHub Pages will initiate an automated deployment action. After approximately 60 seconds, your site will be live at:
   👉 **`https://andreasaar.github.io/traffic_accident_predictor/`**

### Continuous Update Workflow
Whenever new weather forecasts or model retrainings occur:
```bash
# 1. Regenerate the static showcase and manifest
python -m visualization.export_static_map

# 2. Commit and push the generated docs/ assets
git add docs/
git commit -m "chore(showcase): refresh 10-day forecast showcase and manifest"
git push origin main
```
GitHub Pages will automatically pick up the new `docs/index.html` and update the live URL within 1–2 minutes.

---

## 4. How the Second Webpage Repo Should Consume This

If you are developing a **central portfolio website** (e.g. `username.github.io` or `master-portfolio`) that showcases multiple projects, here is how the portfolio repo's agent can connect to and display this project:

### Repository Coordinates & URLs
* **GitHub Repository:** `https://github.com/AndreasAAR/traffic_accident_predictor`
* **Local Path (on this machine):** `c:\Projects\Personal\weather_traffic_incident_prediction_sweden`
* **Live Showcase URL:** `https://andreasaar.github.io/traffic_accident_predictor/`
* **Live Manifest Contract:** `https://andreasaar.github.io/traffic_accident_predictor/manifest.json`

---

### Integration Option A: Project Card + Live Badge + Iframe Modal (Recommended)
On your portfolio page, display a clean project card with verified metrics from `manifest.json`. When the recruiter clicks "Open Interactive Forecaster", launch a full-screen or modal iframe.

#### Sample HTML / Vanilla JS:
```html
<!-- Project Card in Portfolio -->
<div class="project-card">
  <div class="badge-row">
    <span class="badge badge-success">LIVE 10-DAY FORECAST</span>
    <span class="badge">LightGBM Poisson (Deviance: 0.504)</span>
    <span class="badge">DuckDB + dbt</span>
  </div>
  <h3>🇸🇪 Swedish Traffic Incident Risk Forecaster</h3>
  <p>
    Production-grade data lakehouse forecasting 10-day regional road incident probabilities
    across Sweden using SMHI open data and Poisson regression with exposure offsets.
  </p>
  <div class="actions">
    <button onclick="openShowcaseModal()" class="btn btn-primary">
      Open Interactive Map ↗
    </button>
    <a href="https://github.com/AndreasAAR/traffic_accident_predictor" target="_blank" class="btn btn-secondary">
      Peek Code on GitHub
    </a>
  </div>
</div>

<!-- Modal Container -->
<div id="showcaseModal" class="modal" style="display:none;">
  <div class="modal-dialog">
    <div class="modal-header">
      <h3>Swedish Traffic Risk Forecaster (Live Demo)</h3>
      <button onclick="closeShowcaseModal()">✕</button>
    </div>
    <iframe
      src="https://andreasaar.github.io/traffic_accident_predictor/"
      width="100%"
      height="860px"
      style="border: none;"
      allowfullscreen>
    </iframe>
  </div>
</div>

<script>
  function openShowcaseModal() {
    document.getElementById('showcaseModal').style.display = 'block';
  }
  function closeShowcaseModal() {
    document.getElementById('showcaseModal').style.display = 'none';
  }
</script>
```

---

### Integration Option B: Dynamic Build-Time Data Fetching (Astro / Next.js / Vite)
If your portfolio uses a modern static site generator (Astro, Next.js, or Vite), you can fetch `manifest.json` at build time so project statistics, badges, and test counts update dynamically without editing markdown:

```typescript
// Example: src/data/projects.ts in portfolio repo
export async function getTrafficPredictorManifest() {
  const response = await fetch("https://andreasaar.github.io/traffic_accident_predictor/manifest.json");
  if (!response.ok) {
    throw new Error(`Failed to load manifest: ${response.statusText}`);
  }
  return await response.json();
}
```

---

### Integration Option C: Multi-Project Monorepo / Git Submodule
If you prefer hosting the sub-page directly under your portfolio domain (e.g. `https://username.github.io/projects/traffic-predictor/`):

```bash
# In the portfolio repository:
git submodule add https://github.com/AndreasAAR/traffic_accident_predictor.git submodules/traffic-predictor

# In your build script (package.json):
# Copy the pre-rendered docs/ to your build output:
# cp -r submodules/traffic-predictor/docs/ dist/projects/traffic-predictor/
```

---

## 5. Local Testing & Verification Checklist

To preview the static showcase locally before deploying:
```bash
# Navigate to repository root
cd c:\Projects\Personal\weather_traffic_incident_prediction_sweden

# Run Python's built-in lightweight HTTP server
python -m http.server 8080 --directory docs

# Open your browser at:
# http://localhost:8080
```

### Verification Checks:
- [x] Does the top header display the project title and live badges?
- [x] Does clicking each date pill update the Sweden choropleth colors instantly?
- [x] Do the 4 top KPI cards (Total Expected Dispatches, Elevated Counties, Halka Alerts, Baseline Delta) calculate correctly for each date?
- [x] Does clicking a county polygon reveal full meteorological details (temperature, 24h delta, precipitation, wind gust, halka freeze-thaw transition)?
- [x] Does clicking "Architecture Specs" expand the collapsible technical drawer?
- [x] Does `docs/manifest.json` validate against the JSON schema?

---

## 6. Key Contact & Links
* **Repository Maintainer:** Andreas (`AndreasAAR`)
* **GitHub Remote:** [AndreasAAR/traffic_accident_predictor](https://github.com/AndreasAAR/traffic_accident_predictor)
* **Live Showcase (once enabled):** [andreasaar.github.io/traffic_accident_predictor](https://andreasaar.github.io/traffic_accident_predictor/)
* **Local Repository Path:** `c:\Projects\Personal\weather_traffic_incident_prediction_sweden`
