# Architectural Decision Records (ADR) & Design Log

This document tracks significant architectural decisions, constraints, trade-offs, and reasons for non-obvious design choices in the Swedish Traffic Incident Risk Lakehouse.

---

## ADR-001: Standardizing Spatial Granularity on 21 Swedish County Centroids
* **Date:** 2026-10-09
* **Status:** Accepted
* **Context:** Sweden has 290 municipalities (*kommuner*) and 21 counties (*län*). Initially, modeling at the municipality level was considered.
* **Decision:** Standardize all spatial aggregation, meteorological station joins, and predictive modeling on Sweden's 21 County Centroids.
* **Rationale & Trade-offs:**
  * **Zero-Inflation:** At the municipality level, incident frequency is heavily zero-inflated ($>98\%$ of municipality-day pairs have 0 accidents). At the county level, daily counts exhibit sufficient signal and variance for Poisson modeling.
  * **Computational Efficiency:** 290 municipalities $\times 24\text{ hours} \times 10\text{ forecast days} = 69,600$ points per forecast cycle, risking rate limits and out-of-memory errors on local machines. 21 centroids evaluate in milliseconds.
  * **Operational Fit:** Emergency dispatch coordinators (*Räddningstjänsten* and *Polisregioner*) deploy strategic resources at the regional/county level, not per municipality block.

---

## ADR-002: Transitioning from Heavy Enterprise Tools to Fast In-Process Lakehouse
* **Date:** 2026-10-10
* **Status:** Accepted
* **Context:** Early specifications explored distributed enterprise tooling (Trino, Apache Airflow, MinIO, Hive Metastore).
* **Decision:** Replace distributed enterprise services with an in-process local lakehouse stack:
  * **Analytical SQL:** **DuckDB** + **`dbt-duckdb`** reading local Parquet/JSON partitions directly.
  * **Orchestration:** Custom lightweight Python pipeline runner (`scripts/run_daily_pipeline.py`) triggered by OS Task Scheduler (`StartWhenAvailable`).
  * **Metadata & Tracking:** Local **SQLite** (`data/ingestion_metadata.db` and `mlops/mlflow.db`).
* **Rationale & Trade-offs:**
  * **Zero Idle Overhead:** Running Docker containers for Trino, Celery, and MinIO consumes 4–8 GB RAM 24/7. The local stack consumes 0 MB RAM when idle and operates in-process with C++ vectorization.
  * **Portfolio Showcase:** Demonstrates modern modern data stack pragmatism (DuckDB + dbt) without unnecessary cloud costs or local compute exhaustion.

---

## ADR-003: SMHI API Modernization (`snow1g` v1 with Gzip Snapshots & Content Hashing)
* **Date:** 2026-10-11
* **Status:** Accepted
* **Context:** The historical SMHI forecast endpoint `pmp3g` was permanently shut down in March 2026.
* **Decision:** Migrate to the active SMHI `snow1g` point forecast API (version 1) and archive snapshots using `.json.gz` compression with content-hash deduplication (`is_forecast_unchanged`).
* **Rationale & Trade-offs:**
  * **Forecast Reproducibility:** SMHI only serves the *current* forecast; historical forecasts cannot be re-fetched. Without saving snapshots, backtesting forward inference models against real historical forecasts would be impossible.
  * **Storage Optimization:** Saving raw JSON every 3 hours would waste disk space. Gzip compression reduces size by $>85\%$, and content-hash comparison skips saving identical model runs.

---

## ADR-004: Dual-Horizon Modeling & 4-Layer Anti-Leakage Defense
* **Date:** 2026-10-11
* **Status:** Accepted
* **Context:** Traffic incident prediction easily suffers from temporal leakage (e.g. using accident dispatch time in weather aggregations) and extreme class imbalance.
* **Decision:** Implement a dual-horizon framework backed by a 4-layer anti-leakage defense:
  1. **Dual Horizons:** Tactical Real-Time ($T+1$ to $T+24$ hours) using Polisen sliding window + MetObs; Strategic Forward ($T+1$ to $T+10$ days) using historical accident counts + `snow1g` forecasts.
  2. **Layer 1 (Temporal Separation):** Strict `TimeSeriesSplit` cross-validation with a 24-hour embargo gap. Random $K$-fold splits are prohibited.
  3. **Layer 2 (Exposure Offsets):** Inclusion of $\log(\text{Registered Passenger Cars})$ as an offset term in the Poisson formulation to avoid confounding population scale with weather risk.
  4. **Layer 3 (SHAP Attribution Ceiling):** Automated sentinel aborts model registration if any single feature accounts for $>65\%$ of model attribution.
  5. **Layer 4 (Out-of-Time Testing):** Final holdout test set strictly positioned after all training periods.

---

## ADR-005: Machine-Readable `metadata.json` Registry for Source Freshness & Lineage
* **Date:** 2026-10-12
* **Status:** Accepted
* **Context:** Ingestion scripts previously relied on ad-hoc update intervals or parsing Markdown documentation to know when to run.
* **Decision:** Introduce a formal `metadata.json` contract for every dataset directory (`data/<source>/metadata.json`) validated by [`ingestion/source_registry.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/source_registry.py).
* **Rationale & Trade-offs:**
  * **Programmatic Freshness:** Pipeline runners can query `metadata.json` alongside `data/ingestion_metadata.db` to determine if a dataset is fresh or needs an update, without executing heavy network calls or regex parsing.
  * **Human + Machine Harmony:** `metadata.json` stores strict SLAs and cron definitions, while `metadata.md` retains human-readable qualitative notes and API documentation.

---

## ADR-006: SQLite Test Audit Log (`test_runs`) Replacing Static Text Logs
* **Date:** 2026-10-12
* **Status:** Accepted
* **Context:** Logging test run outputs to a static text file (`test_run_log.txt`) caused unformatted logs, merge conflicts, and lacked programmatic queryability.
* **Decision:** Replace `test_run_log.txt` with a `pytest_sessionfinish` hook in [`tests/conftest.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/conftest.py) recording runs into the `test_runs` table of [`data/ingestion_metadata.db`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/data/ingestion_metadata.db), backed by [`tests/log_reporter.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/log_reporter.py).
* **Rationale & Trade-offs:**
  * **Structured Observability:** Test timestamps, duration, pass/fail counts, and specific failing node IDs are indexed in SQLite. Developers can query trends (`SELECT * FROM test_runs ORDER BY timestamp DESC LIMIT 10`) or run `python -m tests.log_reporter`.
  * **Zero Manual Burden:** Runs automatically every time `pytest` finishes; impossible for developers to forget or misformat.

---

## ADR-007: Two-Tier Documentation Architecture (Overhead Maps + Scoped Module READMEs)
* **Date:** 2026-10-13
* **Status:** Accepted
* **Context:** As the project expands, centralized markdown files risk becoming bloated and overwhelming for quick scanning.
* **Decision:** Establish a two-tier documentation hierarchy:
  1. **Tier 1 (Overhead Maps in `specs/`):** `ARCHITECTURE.md`, `CODEMAP.md`, `DECISIONS.md`, and `GUIDELINES.md` provide fast-scan system blueprints, navigation tables, and cross-cutting rules.
  2. **Tier 2 (Scoped Module READMEs):** Each functional directory (`ingestion/`, `dbt_project/`, `models/`, `mlops/`, `scripts/`, `visualization/`, and `data/*/`) maintains a scoped `README.md` or `metadata.md` holding isolated configuration, command cheatsheets, and deep technical context.
* **Rationale & Trade-offs:**
  * Prevents overhead documents from exceeding scanning limits while preserving rich context exactly where the work happens.

---

## ADR-008: 19-Year STRADA Monthly Baseline Prior & Online Residual Calibration
* **Date:** 2026-10-20
* **Status:** Accepted
* **Context:** The live Polisen event stream provides real-time event alerts but lacks long historical depth, making it difficult for the ML model to learn regional macro-seasonality and baseline accident frequencies from scratch without over-fitting to short-term data.
* **Decision:**
  1. Extract a 19-year monthly aggregated accident baseline (2007–2025+) from Trafikanalys/STRADA (`dbt_project/seeds/county_monthly_baseline.csv`).
  2. Join `daily_baseline_rate` and `seasonal_multiplier` into both daily training marts and forward 10-day forecast marts via dbt.
  3. Formulate the prediction task as learning weather risk multipliers around the historical baseline rather than unanchored raw dispatch counts.
  4. Implement an online sequential Bayesian/EMA calibration loop (`update_online_calibration`) that scales regional predictions ($\alpha_i \in [0.5, 2.0]$) in response to live daily dispatch residuals without requiring full model retraining.
* **Rationale & Trade-offs:**
  * **Bayesian Prior Strength:** Anchors sparse short-term dispatches against 19 years of verified Swedish road safety data, preventing regional bias.
  * **Instant User Interpretability:** Users can view both expected incidents and relative risk multipliers ($\hat{y} / y_{\text{base}}$) showing $+/-$ % risk compared to a normal month.

---

## ADR-009: Phased Evaluation of STRADA Macro Features in Dispatch Models (Initial Ablation & 90-Day Review Gate)
* **Date:** 2026-10-20
* **Status:** Proposed / Review Gate Pending (~90 Days)
* **Context:** An ablation study tested whether including STRADA macro baseline features (`daily_baseline_rate`, `seasonal_multiplier`) directly inside the LightGBM input feature matrix improves or hinders prediction of short-term police incident dispatches.
* **Initial Findings (6-Day Initial Sample):**
  * Excluding STRADA from direct tree inputs reduced Poisson deviance from `0.5379` to `0.5042` (-6.3%) and RMSE from `0.2856` to `0.2608` (-8.7%).
  * Root Cause: High numerical variance and scale asymmetry (STRADA hospital casualty counts reach 24/day while daily police dispatches are 0–3/day) caused the decision trees to prioritize macro baseline splits (200 splits), shadowing subtle real-time meteorological signals (`near_freezing_humidity_hours`, `avg_relative_humidity_pct`).
* **Decision:**
  1. Do not prematurely discard the features based on an underpowered 6-day sample.
  2. Maintain STRADA features in the lakehouse data marts (`mart_county_risk_daily`, `mart_forecast_10d_features`) and keep them actively serving as the user-facing baseline denominator ($\hat{y} / y_{\text{base}}$) and Tab 2 macro KPI product.
  3. Schedule a formal **90-Day Review Gate (Q1 2027)** to re-run the ablation study across a full 3-month sample of winter weather dispatches (~1,890 county-days) before permanently locking the feature contract.

---

## ADR-010: Static UI Showcase Duplication & Multi-Project Web Adapter
* **Date:** 2026-10-20
* **Status:** Accepted
* **Context:** Recruiters evaluate projects in seconds and will not wait for sleeping server containers (Streamlit Cloud/Render) to cold-boot. Furthermore, the author maintains multiple independent data engineering repositories (e.g. Traffic Predictor, Azure DevOps FeedContracts Orchestrator) that must be aggregated into an umbrella GitHub Pages portfolio portal (`username.github.io`).
* **Decision:**
  1. Maintain `visualization/app.py` for local simulation, active feature inspection, and emergency decision support prototyping.
  2. Build a duplicate client-side Single-Page Application (SPA) in `docs/index.html` with vanilla JavaScript/Leaflet.js/Chart.js consuming pre-rendered JSON outputs (`data/predictions/forecast_risk_latest.json`).
  3. Define a standard `docs/manifest.json` contract metadata file allowing the central portfolio hub (`username.github.io`) to discover, embed, and showcase this project dynamically without manual cross-repo copying.
* **Rationale & Trade-offs:**
  * **Sub-Second Load Times:** 100% static hosting on GitHub Pages eliminates container cold-boots and hosting fees.
  * **Decoupled Autonomy:** Models can be trained on any local laptop and pushed to Git; the static UI updates automatically via git pre-push/CI.

---

## ADR-011: Transferring Local Scheduled Fetchers to GitHub Actions Workflows
* **Date:** 2026-10-28
* **Status:** Accepted
* **Context:** Running `PolisenDataFetcher` (every 2 hours) and `SMHIForecastFetcher` (every 3 hours) via local Windows Task Scheduler required the developer laptop to be powered on and awake to avoid sliding-window gaps in Polisen events or missed SMHI `snow1g` forecast runs.
* **Decision:**
  1. Stop and unregister the local Windows Scheduled Tasks (`PolisenDataFetcher`, `SMHIForecastFetcher`, `Polisen Ingestion Daemon`) via [`scripts/unregister_local_tasks.ps1`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/scripts/unregister_local_tasks.ps1).
  2. Transfer recurring ingestion to GitHub Actions workflows ([`.github/workflows/polisen_fetcher.yml`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/.github/workflows/polisen_fetcher.yml) on `0 */2 * * *` and [`.github/workflows/smhi_forecast_fetcher.yml`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/.github/workflows/smhi_forecast_fetcher.yml) on `0 */3 * * *`) sharing a serialized `lakehouse-data-ingestion` concurrency group.
* **Rationale & Trade-offs:**
  * **24/7 Cloud Reliability at Zero Local Cost:** Eliminates gaps when the local machine is powered off while preserving zero background daemon footprint on the workstation.
  * **Serialized Git Persistence:** Using a shared concurrency group (`cancel-in-progress: false`) with `git pull --rebase` prevents binary merge conflicts on `data/ingestion_metadata.db` when 2-hour and 3-hour schedules coincide.

---

## ADR-012: Superseding STRADA in Horizon A, Fixing LightGBM Exposure Offsets, and Calm-Weather UI Redesign
* **Date:** 2026-12-05
* **Status:** Accepted (supersedes ADR-008 & ADR-009 for the Horizon A tactical predictor and web UI)
* **Context:** Dividing Polisen daily predictions (`~0.2–1.3/day`) by STRADA hospital casualty averages (`~0.3–26.8/day`) produced misleading `-99%` UI comparisons, while STRADA's summer-peaking injury construct conflicted with winter-peaking police dispatches. Simultaneously, `LGBMRegressor.predict(X, init_score=...)` silently ignored `init_score` in LightGBM's sklearn wrapper, erasing vehicle exposure scaling at validation and inference time.
* **Decision:**
  1. Permanently exclude STRADA (`daily_baseline_rate`, `seasonal_multiplier`) from Horizon A feature metadata (`models/feature_store.py`), `models/inference.py`, and the static web UI (`docs/index.html`), while retaining `mart_strada_monthly_kpis` strictly for Horizon B macro reporting in Streamlit.
  2. Compute Poisson predictions via `predict_with_offset()` (`np.exp(model.predict(X, raw_score=True) + init_score)`) so `log_registered_vehicles` properly scales every county.
  3. Score each forecast row against a calm, dry counterfactual (`build_calm_weather_features()`) to express pure weather effect as a percentage (`weather_effect_pct`), and rebuild `docs/index.html` using `MyWebpage`'s Pokédex editorial tokens, automatic OS light/night mode + CartoDB tile switching, `?embed=1` iframe support, and a dedicated Forecast vs. Actual Track Record tab.

---

## ADR-013: Strategic Pivot to All-Cause Regional Traffic Incident Prediction & Polisen Vehicle-Type Profiling
* **Date:** 2026-12-06
* **Status:** Accepted (evolves ADR-012 from weather-only framing to a 4-pillar general traffic risk platform)
* **Context:**
  * Restricting the platform's identity to weather-induced risk leaves calm/dry days uninformative (e.g., national weather lift sitting near `+0.2%` across multiple forecast days), even though most Swedish traffic incidents occur in normal weather due to commuter peaks, rush-hour darkness, freight corridors, payday/holiday travel, and wildlife activity.
  * An audit of the local Polisen stream (`n = 509` `Trafikolycka*` events across 36 days, `2026-10-02`–`2026-12-05`) revealed that while the API summary feed names a specific vehicle/road-user type in only **44.4%** of cases, the full scraped Polisen articles name one in **91.2%** of all accidents and **94.5%** of non-wildlife accidents (`79.2%` passenger cars, `12.0%` heavy trucks, `10.4%` bicycles/e-scooters, `6.9%` MC/moped/A-traktor, `4.5%` pedestrians, `2.9%` buses, `0.6%` rail; `25.1%` multi-type collisions).
  * The GitHub remote is already named `AndreasAAR/traffic_accident_predictor`.
* **Decision:**
  1. **Reframe the Platform to All-Cause Traffic Incident Prediction:** Treat weather as **one of four additive log-rate risk pillars** rather than the sole thesis:
     * **Pillar 1 — Exposure & Multi-Class Fleet Mix:** Expand Trafikanalys exposure from passenger cars alone to registered vehicle counts by class (passenger cars, heavy trucks, buses, motorcycles/mopeds, A-traktorer).
     * **Pillar 2 — Swedish Mobility & Calendar Dynamics:** Add deterministic calendar features for weekday/weekend, Swedish public holidays (*röda dagar*), school breaks (*höstlov*, *sportlov*, *jultrafik*), and payday weekends (*löningshelg* around the 25th).
     * **Pillar 3 — County-Latitude Daylight & Twilight:** Compute astronomical sunrise/sunset, total daylight hours, and rush-hour darkness flags from each of the 21 county centroids' latitude (zero external APIs; major non-weather driver across Sweden's north–south gradient).
     * **Pillar 4 — Meteorological Hazards (Conditional Multiplier):** Retain SMHI `snow1g` 10-day forecasts and the calm-weather counterfactual so users see **total expected risk vs. county normal** cleanly decomposed into **Calendar/Daylight lift vs. Weather lift**.
  2. **Continuous Polisen Vehicle-Type Extraction:** Extract normalized English snake_case `vehicle_types` (`passenger_car`, `heavy_truck`, `bus`, `motorcycle_moped`, `tractor_work_vehicle`, `bicycle_scooter`, `pedestrian`, `rail`) plus `has_heavy_vehicle`, `has_vulnerable_road_user`, and `is_multi_vehicle_type` in [`ingestion/polisen_article_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/polisen_article_fetcher.py) (both live on every scheduled GitHub Actions run and offline via `enrich_cached_articles()`), and expose them in [`stg_polisen_articles.sql`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/dbt_project/models/staging/stg_polisen_articles.sql).
  3. **Phased Multi-Segment Modeling (Respecting Sample Size):** With 36 days (`509` crashes) currently accumulated, model **Total Incidents** and **Passenger Cars** first while displaying observed **Vehicle-Type & Severity Breakdowns** (`heavy_truck` blockage risk, vulnerable-road-user injury risk). Promote dedicated **Heavy Freight** and **Vulnerable Road User** predictive sub-models once continuous ingestion crosses ~60–90+ days.
  4. **Guardrails Against Common Pitfalls:**
     * Never replace county-normalized relative risk with raw counts alone (otherwise Stockholm/Västra Götaland/Skåne stay permanently red).
     * Keep Trafikverket Open API (active roadworks/*vägarbete*, live traffic flow) strictly as an optional Phase 7+ enhancement so fragile new APIs do not stall the core zero-API feature upgrades.

---

## ADR-014: Driven VKT Exposure Anchor, Coordinate-Free Trees, Walk-Forward Verification, & Operational Load UI
* **Date:** 2026-12-06
* **Status:** Accepted
* **Context:**
  1. Using `centroid_lat`/`centroid_lon` inside LightGBM allowed trees to memorize county identities (`43.3%` gain), while passing `init_score` without the log base-rate intercept caused LightGBM (`boost_from_average=false`) to start from `exp(0)=1.0`/county and over-predict total dispatches by ~2×.
  2. Scoring historical days in-sample masked true generalization, and Polisen polling outage gaps (`2026-10-29`–`30`) injected artificial zero days.
  3. Emergency crews and motorists need explicit **expected accident counts, callout ranges, road blockages, and rate per 100M driven km** rather than abstract `+73%` ratios or raw `°C` clutter.
* **Decision:**
  1. Ingest county annual driven mileage from Trafikanalys (`api.trafa.se`, `t10094`/`t10092`/`t10091`/`t10093`) and compute 2015–2025 county crash mode shares (`county_historical_crash_shares.json`) combining light + heavy trucks and subtracting pedestrian sidewalk slips (`Gående fallolyckor`).
  2. Anchor `init_score = compute_log_vkt_rate(...) + log_daily_vkt`, remove `centroid_lat`/`centroid_lon` from `FEATURE_COLUMNS`, filter `int_county_weather_incidents.sql` strictly to dates with active Polisen polling, and score the Track Record tab via strict expanding-window walk-forward folds.
  3. Lead the UI with `Estimated Sweden accidents` (with `10–90%` range), `Estimated road-blockage callouts`, `Total Load` vs. `Per 100M km` map lenses, and accessible `ⓘ` tooltips across metrics and drivers.

---

## ADR-015: Polisen Target Recovery, Gap-Safe Weather Lags, & Deterministic Swedish Calendar/Solar Layer
* **Date:** 2026-12-06
* **Status:** Accepted
* **Context:**
  1. Polisen's API uses possessive `-s län` suffixes for 16 consonant-ending counties (`Stockholms län`), which failed exact joins against canonical `county_centroids.csv` names (`Stockholm`), silently zeroing out 16 counties (and omitting `Trafikolycka, *` subtypes dropped another ~26% of dispatches).
  2. Multi-week polling gaps allowed row-based `LAG()` in `int_county_weather_incidents.sql` to copy Oct 28 temperatures onto Dec 5, while partial boundary dates (`< 30` Polisen events/day) and a `forecasts_20261*` file glob introduced truncation and 2027 rollover risks.
  3. Flat annual `daily_million_vkt` and coarse monthly daylight/holiday flags missed Swedish weekday/weekend traffic shifts, *klämdagar*, county-specific *sportlov* weeks, evening vs. morning commute darkness/glare, and ISO-week wildlife species shifts.
* **Decision:**
  1. Normalize Polisen county names in `stg_polisen_events.sql` and `stg_polisen_articles.sql` by stripping `-s` suffixes with a nearest GPS centroid fallback, include `Trafikolycka%` subtypes, exclude partial boundary days (`< 30` total Polisen events), guard `LAG()` with `date_diff('day', prev_weather_date, incident_date) = 1`, and widen SMHI globs to `forecasts_*T*Z.json.gz`.
  2. **Reject synthetic accident backfilling** for missed polling gaps (per project rule against invented accident counts and to keep walk-forward Poisson deviance honest).
  3. Add [`scripts/build_swedish_calendar_seed.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/scripts/build_swedish_calendar_seed.py) (`stg_swedish_calendar.sql`), ISO-week wildlife priors (`roe_deer_share`, `wild_boar_share`), commute-hour solar angles, and `calendar_vkt_multiplier`-scaled `daily_million_vkt`/`log_daily_vkt` across both training and inference marts (dropping monotonic `day_of_year`).

---

## ADR-016: Compact Trafikverket Road-State Archival Without Immediate Feature Coupling
* **Date:** 2026-12-06
* **Status:** Accepted
* **Context:** Live probing of `https://api.trafikinfo.trafikverket.se/v2/data.json` showed: (1) `WeatherMeasurepoint` (v2.1) exposes ~835 RWIS roadside stations with asphalt surface temperature and grip (frequently showing sub-zero black-ice conditions even when air temp > 0°C), (2) `RoadCondition` (v1.2) covers ~825 *väglag* segments across all 21 counties, (3) `Situation` (`road.trafficinfo` v1.6) provides scheduled `Vägarbete` (past $T+10$) and `Hinder` while deleting `Olycka` as soon as cleared, and (4) `TrafficFlow` covers only Stockholm and Västra Götaland. Storing raw 835-station / 2,500-situation JSONs every 3h would bloat Git, and zero archived days exist yet for training.
* **Decision:**
  1. Archive only pre-aggregated **21-county snapshots** (`~11–12 KB`/snapshot) in [`ingestion/trafikverket_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/trafikverket_fetcher.py) partitioned monthly (`data/trafikverket/trafikverket_road_state_YYYY_MM.json`) and piggybacked onto the existing 3-hour SMHI GitHub Action (gracefully skipped when `TRAFIKVERKET_API_KEY` is unset).
  2. Exclude Trafikverket from LightGBM `FEATURE_COLUMNS` until 30+ days of paired Polisen + Trafikverket snapshots accumulate, keeping forward `Situation` (`Vägarbete`) and $T+0..T+1$ RWIS/*väglag* cleanly separated by horizon.

---

## ADR-017: Automated Daily Pipeline Action, 35-Day Trafikverket Auto-Gate, & Live Road-State UI
* **Date:** 2026-12-08
* **Status:** Accepted
* **Context:** Polisen, SMHI, and Trafikverket snapshots ingest every 2–3 hours via GitHub Actions, but model retraining, 10-day inference, and `docs/index.html` regeneration previously required manual local runs. Meanwhile, Trafikverket features need ~35 days of winter archive before training, though live asphalt temp and *väglag* provide immediate operational value in the map UI.
* **Decision:**
  1. Add [`.github/workflows/daily_pipeline.yml`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/.github/workflows/daily_pipeline.yml) running daily at `05:30 UTC` (`dbt seed && dbt run`, `train_predictor`, `inference`, `export_static_map`) under the shared `lakehouse-data-ingestion` concurrency group.
  2. Implement `resolve_active_features(..., min_tv_days=35)` in [`models/feature_store.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/models/feature_store.py) backed by [`stg_trafikverket_road_state.sql`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/dbt_project/models/staging/stg_trafikverket_road_state.sql) so `tv_*` features automatically exclude themselves until 35 paired days are archived, then activate seamlessly without code edits.
  3. Surface latest Trafikverket RWIS asphalt vs. air temperature (with Black-Ice Alert), `% difficult/ice-snow väglag`, and severe roadworks directly inside county map popups in [`visualization/export_static_map.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/visualization/export_static_map.py).

---

## ADR-018: Automated Territorial State-Road VKT Scraper & SCB Monthly Tourism Priors
* **Date:** 2026-12-08
* **Status:** Accepted
* **Context:** Registered vehicle VKT (`reglan`) inflates Stockholm due to corporate/leasing fleets while undercounting heavy transit corridors (Jönköping E4/Rv40, Halland E6, Jämtland ski routes). Simultaneously, unfamiliar tourist drivers surge sharply on Gotland (`>3,000` guest nights/1k residents in July vs `258` in Dec) and in ski counties during winter. Live probing showed Trafikverket publishes its official `trafikarbetet-pa-statliga-vagnatet-*.xlsx` workbook directly on `bransch.trafikverket.se`, and SCB PxWebApi (`NV1701T5BM`) serves monthly county guest nights up through 2021 (while Tillväxtverket holds 2025+ behind an interactive UI portal).
* **Decision:**
  1. Automate territorial VKT ingestion in [`ingestion/trafikverket_bransch_scraper.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/trafikverket_bransch_scraper.py) (`TA YYYY` latest sheet -> `county_territorial_vkt.json`) and expose `state_road_heavy_truck_share` and `territorial_vs_registered_vkt_ratio` via [`stg_vehicle_exposure.sql`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/dbt_project/models/staging/stg_vehicle_exposure.sql).
  2. Automate SCB monthly guest nights via [`ingestion/scb_guest_nights_fetcher.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/scb_guest_nights_fetcher.py) (`NV1701T5BM`, with optional manual override support from `data/raw_manual/tillvaxtverket_guest_nights_*.csv` for 2025+ exports) and expose `guest_nights_per_1k_pop` and `tourism_seasonality_index` via [`stg_county_tourism.sql`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/dbt_project/models/staging/stg_county_tourism.sql).

---

## ADR-019: Guarded `daily_pipeline.yml` Autostash Fix, Continuous CI (`ci.yml`), & 14-Evening Portfolio Plan
* **Date:** 2026-12-13
* **Status:** Accepted
* **Context:** Scheduled runs of `daily_pipeline.yml` on Dec 9–12 executed all analytics steps cleanly but failed during `git pull --rebase` at push time because unconditionally regenerating `data/calendar/swedish_calendar_county.parquet` left an unstaged binary diff. Meanwhile, no push/PR CI workflow ran `dbt test` + `pytest`, and upcoming portfolio improvements lacked a dedicated multi-session execution plan.
* **Decision:**
  1. Persist the 14-evening improvement roadmap in [`specs/portfolio_14_evenings.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/specs/portfolio_14_evenings.md) integrated into Phase 8 of [`specs/roadmap.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/specs/roadmap.md).
  2. Guard `swedish_calendar_county.parquet` creation in `daily_pipeline.yml` and pass `--autostash` to `git pull --rebase` so transient build files cannot block automated commits.
  3. Add [`.github/workflows/ci.yml`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/.github/workflows/ci.yml) executing `dbt seed`, `dbt run`, all `27` `dbt test` contracts, and `pytest tests -q` on pushes/PRs to `main`, and surface live status badges in [`README.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/README.md).

---

## ADR-020: Portfolio `README.md` Overhaul, Continuous Documentation Guardrails, & `ci.yml` Parity
* **Date:** 2026-12-17
* **Status:** Accepted
* **Context:** `ci.yml` failed its Python test step on `ubuntu-latest` due to missing `beautifulsoup4`, while `README.md` still contained dead local `file://` URLs and outdated metrics. Adding an MCP Server extension plan to the roadmap also highlighted the need to keep public showcase documentation automatically synchronized as features ship.
* **Decision:**
  1. Add `beautifulsoup4` to [`.github/workflows/ci.yml`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/.github/workflows/ci.yml) so full CI (`dbt test` + `pytest`) passes on clean Linux runners.
  2. Rewrite [`README.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/README.md) with relative GitHub links, a Mermaid architecture diagram, 4-pillar operational framing, concrete engineering lessons (`ADR-014`–`ADR-019`), and reproducible Quick Start steps.
  3. Update [`AGENTS.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/AGENTS.md) so every significant change keeps `README.md`, `specs/roadmap.md`, and `specs/portfolio_14_evenings.md` synchronized with zero `file://` links, guarded in CI by [`tests/test_docs_hygiene.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/test_docs_hygiene.py).












