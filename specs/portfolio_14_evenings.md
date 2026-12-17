# 14-Evening Portfolio Excellence Plan

A focused 14-session (~1–2h/evening) roadmap to turn the **Swedish Regional Traffic Incident Predictor** into a recruiter-ready, benchmarked, production-reliable MLOps & data engineering showcase.

---

## Phase 1: First-30-Seconds Impression & Production Reliability (Evenings 1–3)

### Evening 1 — Fix `daily_pipeline.yml` + Add CI (`ci.yml`) & Live Badges
- **Status:** `[x]` *(Completed 2026-12-13)*
- **Goal:** Make daily automated retraining & GitHub Pages updates succeed reliably and prove test health automatically on every push.
- **Concrete Deliverables:**
  - Fix `.github/workflows/daily_pipeline.yml` (guard `swedish_calendar_county.parquet` regeneration and add `--autostash` to `git pull --rebase` so unstaged runtime files never block pushes).
  - Add `.github/workflows/ci.yml` running `dbt seed`, `dbt run`, `dbt test`, and `pytest tests -q` on pushes/PRs to `main`.
  - Add live CI, Daily Pipeline, Fetchers, and Live Demo badges at the top of `README.md`.
- **Portfolio Payoff:** First-glance engineering credibility — green automation badges and a live showcase that updates every morning without manual intervention.

### Evening 2 — Portfolio-Grade `README.md` Overhaul
- **Status:** `[x]` *(Completed 2026-12-17)*
- **Goal:** Ensure a hiring manager scanning the GitHub landing page grasps the architecture, live demo, and engineering depth in 30 seconds.
- **Concrete Deliverables:**
  - Replace all local `file:///c:/...` links in `README.md` with working relative GitHub links and update copy from legacy milestones to the live 7-source VKT/Trafikverket/GitHub Actions platform.
  - Add a prominent **"Open Live 10-Day Forecast ↗"** hero button and a high-contrast dark-mode UI preview screenshot/banner.
  - Add a clean **Mermaid architecture diagram** (`Open Data -> GitHub Actions -> DuckDB/dbt -> LightGBM Poisson -> GitHub Pages`) and a **"Real Engineering Lessons"** callout (the `-s län` bug recovery, coordinate-free trees, VKT `init_score` anchoring, 35-day auto-gate).
- **Portfolio Payoff:** Clear narrative storytelling backed by concrete debugging wins.

### Evening 3 — One-Command Reproducibility & Unified Runner
- **Status:** `[ ]`
- **Goal:** Let any external engineer clone the repo, install dependencies, and run the entire lakehouse + test suite in two commands.
- **Concrete Deliverables:**
  - Add a pinned root `requirements.txt` (or `pyproject.toml`) matching GitHub Actions dependencies.
  - Wire a clean single CLI entry point (`python scripts/run_daily_pipeline.py`) that executes calendar check, `dbt seed && dbt run`, training, inference, and UI export idempotently (with `--skip-ingest` and unit tests).
- **Portfolio Payoff:** Reproducible, clone-and-run engineering hygiene.

---

## Phase 2: Statistical Rigor & Baseline Proof (Evenings 4–7)

### Evening 4 — Multi-Model Walk-Forward Benchmark & Interval Calibration
- **Status:** `[ ]`
- **Goal:** Quantitatively prove LightGBM beats simple baselines on the exact same walk-forward folds.
- **Concrete Deliverables:**
  - Evaluate **(1) Naive VKT Rate** (zero-ML seasonal exposure baseline), **(2) Regularized Poisson GLM**, and **(3) LightGBM Poisson** side-by-side on identical expanding-window holdout dates.
  - Compute empirical `10–90%` prediction interval coverage (target ~80%) and render the model comparison table on View 2 (Track Record).
- **Portfolio Payoff:** Moves claims from *"we trained LightGBM"* to *"here is the exact deviance/MAE gain over baselines and verified uncertainty calibration."*

### Evening 5 — Per-County Local SHAP Explanations
- **Status:** `[ ]`
- **Goal:** Explain *why* a specific county's risk is elevated today rather than showing only global feature importance.
- **Concrete Deliverables:**
  - Compute `TreeExplainer` local SHAP log-rate contributions at inference time for every `(forecast_date, county_code)` row (`top 3` positive/negative plain-English drivers exported to `forecast_risk_latest.json`).
- **Portfolio Payoff:** Genuine model interpretability per county-day (e.g., *"+18% Freeze–thaw crossing · +12% Heavy freight corridor · −9% Weekend drop"*).

### Evening 6 — Working `mlops/` Drift, Freshness & Contract Monitor
- **Status:** `[ ]`
- **Goal:** Turn the `mlops/` design documents into working production observability code.
- **Concrete Deliverables:**
  - Implement `mlops/health_monitor.py` checking feature distribution drift (training window vs. 10-day forecast), source freshness across all 7 feeds (`ingestion/source_registry.py`), and `dbt test` contract status, exporting `data/predictions/system_health.json`.
- **Portfolio Payoff:** Bridges modeling and production MLOps.

### Evening 7 — Forecast Lead-Time Skill Decay & SMHI vs. Trafikverket Check
- **Status:** `[ ]`
- **Goal:** Quantify how prediction accuracy changes from $T+1$ to $T+7$ and validate SMHI ice predictions against real road sensors.
- **Concrete Deliverables:**
  - Add an evaluation script measuring walk-forward error vs. lead time (`lead_hours <= 24h`, `48–72h`, `120–168h`) using archived timestamped SMHI snapshots.
  - Cross-check SMHI `road_ice_risk_index` against Trafikverket measured `WeatherMeasurepoint` asphalt temp and `RoadCondition` *väglag* hazards.
- **Portfolio Payoff:** Rare longitudinal forecast-verification rigor rarely seen in personal projects.

---

## Phase 3: Product-Grade Interactive UI (Evenings 8–11)

### Evening 8 — County Slide-Over Detail Drawer + 10-Day Sparkline
- **Status:** `[ ]`
- **Goal:** Replace cramped map popups with an executive Pokédex-style county detail drawer.
- **Concrete Deliverables:**
  - Clicking any county opens a persistent detail drawer showing: a **10-day expected accidents sparkline**, **top 3 local SHAP drivers** (from Evening 5), and the **live Trafikverket asphalt temp / *väglag* / roadworks card**.
- **Portfolio Payoff:** Transforms the map into an analytical decision-support product.

### Evening 9 — Interactive "Weather-Only Lift vs. Full Load" Map Lens
- **Status:** `[ ]`
- **Goal:** Let users visually isolate how upcoming SMHI storms shift risk on top of structural traffic baseline.
- **Concrete Deliverables:**
  - Add a **Weather Lift** lens pill alongside **Total Load** and **Per 100M km**, shading counties by forecast vs. `calm_weather_baseline` delta.
- **Portfolio Payoff:** Visualizes counterfactual causal decomposition intuitively.

### Evening 10 — System & Data Lineage Telemetry Modal
- **Status:** `[ ]`
- **Goal:** Showcase the engineering pipeline health directly inside the UI without cluttering the map.
- **Concrete Deliverables:**
  - Add a compact **"System & Lineage"** drawer/modal surfacing live ingestion timestamps, `X / 35` Trafikverket auto-gate progress, `dbt` + `pytest` pass counts, and source agency attribution.
- **Portfolio Payoff:** Gives technical reviewers instant proof of live data engineering hygiene.

### Evening 11 — Mobile, Iframe (`?embed=1`) & Dark-Mode Polish
- **Status:** `[ ]`
- **Goal:** Guarantee clean presentation across desktop, mobile, dark mode, and the `MyWebpage` portfolio embed.
- **Concrete Deliverables:**
  - Audit responsive breakpoints, iframe height/overflow under `?embed=1`, dark-mode contrast, tooltip edge-clipping, and zero browser console warnings.
- **Portfolio Payoff:** Polished frontend finish with zero layout glitches.

---

## Phase 4: Domain Polish & Portfolio Storytelling (Evenings 12–14)

### Evening 12 — Road Topology (`2+1` vs. Undivided Rural) + Polisen Article Refresh
- **Status:** `[ ]`
- **Goal:** Capture physical highway safety infrastructure and stop missing late Polisen crash updates.
- **Concrete Deliverables:**
  - Scrape Trafikverket *Vägdata per län* to add median-barrier (`2+1` / motorway) vs. undivided `70–90 km/h` rural road shares per county.
  - Update `ingestion/polisen_article_fetcher.py` to allow a one-time refresh of articles initially scraped within `< 6h` of dispatch so late injury/closure edits are captured.
- **Portfolio Payoff:** Higher severity/blockage fidelity and deeper Swedish domain expertise.

### Evening 13 — 30-Day & 35-Day Winter Benchmark Audit & Feature Pruning
- **Status:** `[ ]`
- **Goal:** Conduct the first full statistical checkpoint once 30+ Polisen days and 35 Trafikverket days have accumulated.
- **Concrete Deliverables:**
  - Audit feature importances vs. walk-forward deviance, prune redundant/low-signal features, verify the **35-day Trafikverket Auto-Gate** transition, and benchmark LightGBM vs. GLM before/after RWIS/*väglag* activation.
- **Portfolio Payoff:** Disciplined post-launch model iteration driven by real holdout evidence.

### Evening 14 — Technical Case Study on `MyWebpage` Portfolio
- **Status:** `[ ]`
- **Goal:** Package the technical journey into a concise, high-impact portfolio write-up.
- **Concrete Deliverables:**
  - Publish **"How I Built a \$0 Automated Swedish Traffic Incident Lakehouse"** on `MyWebpage` embedding the live dashboard, linking to `specs/DECISIONS.md` ADRs, and summarizing the architecture and walk-forward results.
- **Portfolio Payoff:** Converts repository work into an interview-ready engineering story.

---

## Post-Sprint Extension: Model Context Protocol (MCP) Server for Agents & LLM Briefings

- **Status:** `[ ]` *(Planned Phase 9 in [`specs/roadmap.md`](./roadmap.md))*
- **Goal:** Let any MCP-compatible AI agent or LLM assistant query the lakehouse, summarize regional dispatch risk, and answer natural-language questions safely without hallucinating numbers or scraping HTML.
- **Concrete Deliverables:**
  - Lightweight read-only Python MCP server (`mcp_server/`) backed directly by `data/predictions/forecast_risk_latest.json`, `data/lakehouse.duckdb`, and `ingestion/source_registry.py`.
  - Typed tools:
    - `get_national_forecast_summary` (daily totals, range, blockages, peak counties)
    - `get_county_risk_briefing` (10-day load, per-100M-km rate, weather/calendar drivers, and local SHAP once Evening 5 lands)
    - `get_live_road_state` (latest Trafikverket asphalt vs. air temps, *väglag* hazard shares, severe roadworks)
    - `get_model_track_record` (walk-forward metrics, benchmark comparisons, source freshness, and 35-day auto-gate status)
  - Offline unit tests and setup snippet for Claude / Antigravity / Cursor MCP configuration.
- **Portfolio Payoff:** Demonstrates modern **AI/Data Engineering interoperability** — turning the analytical lakehouse into both a human decision-support UI and a clean agent-consumable API.
