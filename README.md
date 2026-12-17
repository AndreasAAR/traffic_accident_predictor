# Swedish Regional Traffic Incident Predictor

[![CI Test Suite](https://github.com/AndreasAAR/traffic_accident_predictor/actions/workflows/ci.yml/badge.svg)](https://github.com/AndreasAAR/traffic_accident_predictor/actions/workflows/ci.yml)
[![Daily Pipeline](https://github.com/AndreasAAR/traffic_accident_predictor/actions/workflows/daily_pipeline.yml/badge.svg)](https://github.com/AndreasAAR/traffic_accident_predictor/actions/workflows/daily_pipeline.yml)
[![Polisen Fetcher](https://github.com/AndreasAAR/traffic_accident_predictor/actions/workflows/polisen_fetcher.yml/badge.svg)](https://github.com/AndreasAAR/traffic_accident_predictor/actions/workflows/polisen_fetcher.yml)
[![SMHI & Trafikverket Fetcher](https://github.com/AndreasAAR/traffic_accident_predictor/actions/workflows/smhi_forecast_fetcher.yml/badge.svg)](https://github.com/AndreasAAR/traffic_accident_predictor/actions/workflows/smhi_forecast_fetcher.yml)
[![Live Showcase](https://img.shields.io/badge/Live_Demo-GitHub_Pages-2563eb?logo=leaflet)](https://andreasaar.github.io/traffic_accident_predictor/docs/)

An end-to-end, zero-server analytical lakehouse and Poisson machine-learning platform predicting **daily all-cause traffic accident load** (`T+1` to `T+10` days) across **Sweden's 21 counties**. Built for emergency dispatchers (*Räddningstjänsten*, *Polismyndigheten*, *Ambulans*) and motorists to inspect both **Total Operational Load** (`expected accidents`, `10–90%` range, `estimated road blockages`) and **Distance-Normalized Risk (`Per 100M driven km`)**.

> **[Open Live 10-Day Forecast Dashboard &rarr;](https://andreasaar.github.io/traffic_accident_predictor/docs/)** · **[Portfolio Case Card &rarr;](https://andreasaar.github.io/MyWebpage/projects/traffic-accident-predictor/)** · *Status: Active WIP (accumulating live winter telemetry toward 30/35-day verification benchmarks)*

---

## System Snapshot

| Dimension | Current Implementation |
| :--- | :--- |
| **Coverage** | All **21 Swedish counties** mapped to capital centroids ([`county_centroids.csv`](dbt_project/seeds/county_centroids.csv)) |
| **Live & Public Data Feeds** | **7 sources:** Polisen Events & Full Articles, SMHI `snow1g` (10-day NWP), Trafikanalys Fleet & VKT Mileage, Trafikverket Territorial State-Road VKT, Trafikverket Open API (`WeatherMeasurepoint` / `RoadCondition` / `Situation`), SCB Population & Monthly Guest Nights, and NVR Wildlife Collisions (~395k rows) |
| **ELT & Quality** | **DuckDB + `dbt-duckdb`** — 16 models (staging, intermediate, marts) & **27 automated schema/data tests** |
| **Predictive Engine** | Coordinate-free **LightGBM Poisson Regressor** initialized with exact log-VKT base rates (`56` active features + `4` Trafikverket RWIS/*väglag* signals auto-gated until 35 archived days) |
| **Automation & Cost** | **GitHub Actions + GitHub Pages** (`polisen` 2h, `smhi` + `trafikverket` 3h, daily retrain + UI export at `05:30 UTC`) — **\$0/month infrastructure** |
| **Test Coverage** | **80 automated offline `pytest` checks** + CI enforcement ([`ci.yml`](.github/workflows/ci.yml)) |

---

## Lakehouse & ML Architecture

```mermaid
flowchart LR
    subgraph Sources["Swedish Open Data Feeds"]
        P["Polisen API + Articles<br/>(Every 2h · Vehicle & Blockage NLP)"]
        S["SMHI snow1g Forecast<br/>(Every 3h · 10-Day Hourly NWP)"]
        TV["Trafikverket Open API<br/>(Every 3h · RWIS, Väglag, Vägarbete)"]
        ST["Static & Annual Priors<br/>(Trafikanalys VKT, Bransch TA,<br/>SCB Pop/Tourism, NVR Wildlife,<br/>Deterministic Calendar & Solar)"]
    end

    subgraph Storage["Git-Backed Lakehouse & DuckDB"]
        LAKE["Partitioned JSON & Parquet<br/>(data/)"]
        DBT["dbt-duckdb (16 Models · 27 Tests)<br/>Singular County Join · Gap-Safe Lags"]
    end

    subgraph Model["Poisson Modeling (Daily 05:30 UTC)"]
        FEAT["Coordinate-Free Feature Store<br/>(56 Features + 35-Day TV Auto-Gate)"]
        LGBM["LightGBM Poisson<br/>log(Daily VKT) Exposure Offset<br/>Expanding Walk-Forward Eval"]
    end

    subgraph Delivery["Static Showcase & CI"]
        UI["Pokédex-Clean Leaflet UI<br/>Total Load | Per 100M km<br/>Live RWIS Black-Ice Alerts<br/>(docs/index.html + manifest.json)"]
    end

    P --> LAKE
    S --> LAKE
    TV --> LAKE
    ST --> LAKE
    LAKE --> DBT
    DBT --> FEAT
    FEAT --> LGBM
    LGBM --> UI
```

---

## Four-Pillar Risk Formulation & Operational Metrics

Rather than treating weather in isolation, daily county incident rates combine **four multiplicative log-rate pillars** anchored to each county's **calendar-adjusted driven vehicle-kilometers (`daily_million_vkt`)**:

1. **Exposure, Freight & Tourism Mix:** Active vehicle classes, driven odometer mileage (`trafa.se`), Trafikverket territorial state-road VKT ratios (separating heavy transit corridors like E4 Jönköping and E6 Halland from corporate leasing hubs like Stockholm), and SCB monthly tourist guest nights per 1,000 residents.
2. **Swedish Mobility & Calendar Dynamics:** Deterministic public holidays (*röda dagar*), squeeze days (*klämdagar*), county-specific school breaks (*Sportlov* weeks 7–10, *Påsklov*, *Höstlov*), ski-corridor inflows (Dalarna/Jämtland/Värmland), banking-adjusted 25th paydays (*löningshelg*), and dynamic daily VKT scaling ([`build_swedish_calendar_seed.py`](scripts/build_swedish_calendar_seed.py)).
3. **Commute-Window Solar Angles:** True `Europe/Stockholm` 15-minute solar elevation shares across morning (`07:00–09:00`) and evening (`15:30–18:00`) rush hours, low-angle sun glare hours (*solbländning*, `0°–5°`), and DST clock-shift transition flags.
4. **SMHI Meteorological Hazards & Wildlife Priors:** Freezing precipitation, freeze–thaw *halka* crossings, wind gusts, gap-safe 24h temperature/precipitation memory, and ISO-week county wildlife rates (`moose`, `roe_deer`, `wild_boar`).

**Operational outputs per county-day:**
* **Expected Accident Load (`predicted_incidents`)** + **exact Poisson `10–90%` range** (`p10`–`p90`).
* **Estimated Road-Blockage Callouts (`expected_blockages`)**, scaled dynamically from observed Polisen article blockage rates.
* **Normalized Crash Intensity (`accidents_per_100m_vkt`)** so dispatchers and drivers can switch cleanly between **Total Load** (staffing demand) and **Per 100M km** (per-kilometer driving hazard).
* **Live Trafikverket Telemetry Overlay:** Map popups surface real-time **asphalt vs. air temperatures**, inline **Black-Ice Alerts** (where road surface `<= 0°C` while air temperature is warmer), **% hazardous *väglag***, and active severe roadworks.

---

## Real Engineering Lessons & Trade-Offs

A short list of production bugs caught and design choices recorded in [`specs/DECISIONS.md`](specs/DECISIONS.md):

* **Fixing the `-s län` County Join & Subtype Drop (`ADR-015`):** Polisen emits possessive county names (*Stockholms län*) while canonical tables use singular names (*Stockholm*), silently zeroing out all 16 consonant-ending counties in early runs. Normalizing `-s` suffixes with a nearest-GPS fallback and including `Trafikolycka, *` subtypes recovered **100% of counties** and raised non-zero crash coverage across mainland Sweden.
* **Preventing Spatial & Monotonic Memorization (`ADR-014` / `ADR-015`):** Removing `centroid_lat`, `centroid_lon`, and monotonic `day_of_year` prevented LightGBM from memorizing county identities (`43.3%` gain before removal) and forced balanced splits across humidity, weekday traffic, truck shares, daylight, and wildlife.
* **Anchoring Poisson `init_score` (`ADR-014`):** Setting `init_score = log(observed_vkt_rate) + log_daily_vkt` eliminated a ~2× upward count bias caused by disabled `boost_from_average` with custom offsets.
* **Rejecting Synthetic Accident Backfilling (`ADR-015`):** Polisen polling gaps (`2026-10-29`–`11-26`) and partial boundary days (`< 30` daily events) are excluded rather than fabricated with averages, while 24h weather `LAG()` joins check `date_diff('day', prev_date, incident_date) = 1` so stale temperatures never leak across gaps.
* **35-Day Auto-Gating (`ADR-017`):** Trafikverket RWIS/*väglag* endpoints have no historical backfill API; [`models/feature_store.py`](models/feature_store.py) keeps those 4 features visible in UI telemetry while automatically excluding them from model training until `35` paired winter days are archived.
* **Self-Healing Daily CI/CD (`ADR-019`):** Guarding static seed regeneration and adding `--autostash` to `git pull --rebase` fixed push races between the 2–3h fetchers and [`daily_pipeline.yml`](.github/workflows/daily_pipeline.yml).

---

## Quick Start (Local Reproduction & Testing)

```bash
# 1. Clone repository & install dependencies
git clone https://github.com/AndreasAAR/traffic_accident_predictor.git
cd traffic_accident_predictor
pip install dbt-duckdb duckdb lightgbm scikit-learn scipy pandas pyarrow joblib requests pydantic statsmodels openpyxl pytest beautifulsoup4

# 2. Build dbt seeds, lakehouse views/tables, and run all 27 data quality tests
cd dbt_project && dbt seed --profiles-dir . && dbt run --profiles-dir . && dbt test --profiles-dir . && cd ..

# 3. Train walk-forward model, score 10-day forecast, and rebuild docs/index.html
python -m models.train_predictor
python -m models.inference
python -m visualization.export_static_map

# 4. Run full offline unit & integration test suite (80 tests)
python -m pytest tests -q
```

*Optional for live Trafikverket snapshots:* register a free key at [data.trafikverket.se](https://data.trafikverket.se/) and set `TRAFIKVERKET_API_KEY` in `.env` or environment variables (fetchers skip cleanly if unset).

---

## Repository Navigation & Roadmap Index

| Document / Module | Purpose |
| :--- | :--- |
| [`AGENTS.md`](AGENTS.md) | Operating rules, validation commands, and continuous documentation guardrails |
| [`specs/ARCHITECTURE.md`](specs/ARCHITECTURE.md) | High-level lakehouse data flow and subsystem boundaries |
| [`specs/CODEMAP.md`](specs/CODEMAP.md) | Full file, symbol, entry-point, and test mapping |
| [`specs/DECISIONS.md`](specs/DECISIONS.md) | Architectural Decision Records (`ADR-001` – `ADR-019`) |
| [`specs/roadmap.md`](specs/roadmap.md) & [`specs/portfolio_14_evenings.md`](specs/portfolio_14_evenings.md) | Project milestones, 14-evening excellence sprint, and planned MCP Server (Phase 9) |
| [`ingestion/`](ingestion/README.md) · [`dbt_project/`](dbt_project/README.md) · [`models/`](models/README.md) | Data fetchers, DuckDB SQL models, Poisson feature store & walk-forward trainer |
| [`mlops/`](mlops/README.md) · [`scripts/`](scripts/README.md) · [`visualization/`](visualization/README.md) · [`tests/`](tests/README.md) | MLOps monitoring specs, calendar builder, Leaflet exporter, and test audit suite |
| [`docs/PORTFOLIO_INTEGRATION.md`](docs/PORTFOLIO_INTEGRATION.md) & [`docs/manifest.json`](docs/manifest.json) | Portfolio embed specification and live machine-readable metrics contract |
