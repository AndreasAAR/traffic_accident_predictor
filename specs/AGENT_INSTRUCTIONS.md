# Agent Context & Architecture Guidelines
**Project:** Swedish Traffic Incident Risk & Weather Forecast Lakehouse
**Objective:** End-to-end data platform predicting traffic incident probabilities across Sweden based on SMHI meteorological forecasts. Designed as a decision-support prototype for emergency services (Räddningstjänsten, Polisen, Ambulans) to optimize regional staffing and preparedness. Needs to be somewhat light to run and optimized for local machine, and end product needs a good UI to show recruiters.
**Way**
Use the specs references to get an overview of what to do next. Start with mission.md, then go through the steps one by one.
Use the small module README.mds to fetch or save information as you go, makes the major MD in specs/ stay on point and prevents bloating those, while allowing you to save memory between iterations in detail there. And always keep the instructions in those module README.mds up to date with what you have done.
This also prevents the main specs becoming too long too scan efficiently.
Add small references at top of each file to quicken context when needed.

> **QUICK AGENT REFERENCE (Scan Here First):**
> * **Root Navigation & Rules:** [`AGENTS.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/AGENTS.md)
> * **High-Level Blueprint:** [`specs/ARCHITECTURE.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/specs/ARCHITECTURE.md)
> * **Actionable Code Map:** [`specs/CODEMAP.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/specs/CODEMAP.md)
> * **Architectural Decisions (ADR):** [`specs/DECISIONS.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/specs/DECISIONS.md)
> * **Development Guidelines:** [`specs/GUIDELINES.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/specs/GUIDELINES.md)
> * **Active Roadmap:** [`specs/roadmap.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/specs/roadmap.md)
> * **Data Lake & Ingestion Engine:** DuckDB + `dbt-duckdb` reading `data/` snapshots; SQLite audit at `data/ingestion_metadata.db`

**CRITICAL:** Do not update .md Instructions unless prompted to do so, or if new features are added and this file needs to be updated to reflect the new state of the project.

**GUIDELINES:**
Use the [`specs/GUIDELINES.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/specs/GUIDELINES.md) file for how to work in general and how to work on steps.


---

## 1. System Constraints & Local Runtime (Laptop Optimized)
* **Host Environment:** Windows with native Python 3.11 environment (optional WSL2).
* **Zero-Overhead Directives:**
  * Avoid running heavy JVM/Celery enterprise services (e.g. Trino, Airflow) 24/7 on local laptops.
  * Ingestion and inference run headless via Python scripts scheduled via Windows Task Scheduler (set `StartWhenAvailable` so runs missed while the PC was off or asleep execute on wake).
* **Ingestion Daemons:**
  * Polisen RSS/API is an ephemeral sliding window (only the last ~500 events). A lightweight Python daemon handles polling and lands raw JSON snapshots into `data/polisen/`. This runs independently on schedule.

---

## 2. Tech Stack Reference
* **Storage / Lake:** Structured Parquet & JSON files partitioned in `data/`.
* **Analytical Engine:** DuckDB (in-process vectorized SQL engine executing at C++ speeds with zero background memory).
* **Data Transformation:** dbt-duckdb (Staging schemas, spatio-temporal joins, feature marts, and automated data tests).
* **Orchestration:** Custom lightweight Python pipeline runner (`scripts/run_daily_pipeline.py`): small idempotent steps, skip-if-fresh via `data/ingestion_metadata.db`, retries, and catch-up of missed days. Triggered by Windows Task Scheduler (or WSL cron); no resident daemon. Steps are kept as separate functions with declared inputs and outputs so they can later be wrapped as Dagster assets if a lineage UI is wanted (not required now).
* **MLOps & Tracking:** MLflow (local SQLite backend `mlops/mlflow.db`, model registry, artifact storage) + SHAP for explainability.
* **Frontend / Presentation:** Streamlit + Folium/PyDeck displaying an interactive choropleth risk map of Sweden (plus static HTML export for GitHub Pages).

---

## 3. Data Ingestion & Transformation Flow

### A. Raw Sources
1. **Polisen Events API / RSS:**
   * Feed: `https://polisen.se/api/events`
   * Captures timestamp, event type (e.g., `Trafikolycka`, `Trafikhinder`), location name, GPS coordinates, and administrative region (`län`).
2. **SMHI Meteorological API:**
   * Open Data Weather Forecast via the `snow1g` point forecast API (version 1). The old `pmp3g` endpoint was shut down by SMHI in March 2026 and must not be used.
   * Key features: Air temperature, road surface frost conditions, precipitation type/rate (snow, freezing rain, rain), wind gust, visibility.
3. **Swedish Administrative Geospatial Reference:**
   * GeoJSON polygons for Swedish counties (*län*) or police regions (*polisregioner*).

### B. dbt Modeling Layers (via DuckDB)
* **`staging`:** Standardize schemas, cast ISO timestamps, clean Swedish character encodings (`å, ä, ö`), and validate latitude/longitude bounds.
* **`intermediate`:** Spatial-temporal join assigning each historical traffic incident to the nearest SMHI weather observation station and corresponding county centroid within a 1–3 hour window.
* **`marts`:**
  * `mart_regional_weather_incident_daily`: Aggregated historical incident counts per region with daily weather metrics (freezing threshold crosses, snowfall totals, rain volume).
  * `mart_forecast_inference_features`: SMHI 10-day forecast features aggregated per region ready for model scoring.


  ### C. Supplementary & Historical Data Sources
To create accurate per-capita and per-vehicle risk baselines, the agent should integrate the following Swedish open data sources via batch ingestion:

* **No Synthetic Domain Data:** Never generate hardcoded, synthetic, or mocked domain data (e.g., fake regional accident counts) to bypass ingestion pipelines.
* **Manual Drop Pattern for STRADA/Trafikanalys:** For historical regional accident statistics that require manual CSV/Excel downloads from Trafikanalys/Transportstyrelsen:
  1. Maintain a `/data/raw_manual/` directory with a `.gitkeep` file.
  2. Include a scoped `README.md` in that folder detailing exactly which file the user must download and what to name it (e.g., `strada_regional_accidents.csv`).
  3. Build an ingestion script (`ingestion/load_manual_strada.py`) that checks for the existence of this file. If found, parse it and load it into `data/trafikanalys/`. If absent, log a clear warning instructing the user to download the file, and gracefully exit without failing the pipeline.

**General data treatment**

## Fetching, delta
- Use timestamps on files.
- Save a metadata.md file for each source in its directory, look at it for information about granularity and update rates. Also if info cant be found, and is missing from source webpage or similar, write it down so you dont look again everytime. 
- Do not assume anything not explicitly stated in the data source documentation or webpage, if something is unclear, make an educated guess and write it down in the metadata.md file for that source.
- Also use that logic and write down when youve added a update or download ratio for that source, so that we dont fetch more often than necessary.
- **Fetch Freshness & Observability:** Always check the lightweight SQLite logging database (`data/ingestion_metadata.db`) by querying the `fetch_logs` table (e.g., `SELECT * FROM fetch_logs WHERE source_name = 'X' ORDER BY fetch_timestamp DESC LIMIT 1;`). Use this to determine if a scheduled task failed, if data is stale, or if anomalies occurred, and suggest updates or trigger manual runs accordingly.
- Make a log database of when weve fetched each file, so as to make it easier for you to skip updating/downloading if its not necessary, and making the looktrough speedier. duckdb, sqlite, postgres- whatever seems appropriate.
- Try to use the most optimal storage format for each file type, e.g. use parquet for tabular data, json for semi-structured data, and csv for raw data that needs to be human-readable, json fallback if unsure.

## Lineage
- Use timestamps on rows as well in data, append ingest time.
- Append extra lineage info about where data comes from and how its processed in each step. e.g. polisen api + smhi weather observation + historical accident counts per region + scb population density per region + trafikanalys registered vehicles per region, so its easier for us to follow history of a metric.


4. **Trafikverket Open API (Swedish Transport Administration):**
   * **Endpoint:** `https://api.trafikinfo.trafikverket.se/v2/data.json`
   * **Use Case:** Polisen API only gives a 500-event sliding window. Trafikverket provides historical and real-time data on road conditions, traffic flow, and deviations (accidents/hazards). This is crucial for backfilling historical accident data to train the ML model before the Polisen daemon has collected enough live data.
   * **Authentication:** Requires a free API key. Agent must use environment variables (e.g., `TRAFIKVERKET_API_KEY`).

5. **SCB API (Statistics Sweden / Statistiska centralbyrån):**
   * **Endpoint:** SCB PxWebApi (`https://api.scb.se/`)
   * **Use Case:** Fetching static/yearly demographic data, specifically population density per *län* and *kommun*.
   * **Feature Engineering:** Allows the model to calculate "Incidents per 100,000 inhabitants."

6. **Trafikanalys (Trafa.se) / Transportstyrelsen Open Data:**
   * **Data Type:** Registered vehicles in use (Personbilar i trafik) per county (*län*) and municipality (*kommun*).
   * **Use Case:** Often available as downloadable CSV/Excel files updated monthly or yearly.
   * **Feature Engineering:** Allows the model to calculate "Incidents per 10,000 active vehicles." This normalizes the risk so the model understands that a high absolute number of accidents in Region Stockholm might actually be a lower *relative* risk than a cluster of accidents in Region Jämtland.
7. **Viltolycksrådets data on wildlife accidents.**

---

## 4. Machine Learning & Predictive Modeling
* **Target Objective:** Predict expected incident count or classification risk score (Low, Moderate, Elevated, High) per region for upcoming days ($T+1$ to $T+7$).
* **Model Baseline:** Gradient Boosting (LightGBM/XGBoost) or Poisson Regression suitable for count data with zero-inflation.
* **MLflow Tracking:**
  * Log feature importance (identifying high-impact drivers like sudden freeze after rain).
  * Log evaluation metrics (RMSE, Poisson deviance, F1-macro for risk tiers).
  * Register best model versions in the MLflow Model Registry.
* **Inference Pipeline:** Python task runner (`scripts/run_daily_inference.py`) triggers a daily batch inference task running the registered model against current SMHI 10-day forecasts, writing the scored output to DuckDB / SQLite analytics table `risk_predictions_daily`.

---

## 5. End Target: Sweden Risk Map & Portfolio Deliverable
* **Visual Output:** Interactive map of Sweden divided into 21 counties (*län*) or 7 Police Regions (*Polisregioner*).
* **Core Views:**
  * **Risk Overview:** Choropleth heatmap colored by predicted risk tier for the selected day/week.
  * **Emergency Dispatch Advisory:** Tabular callout showing regions with the highest delta in expected incidents (e.g., *"Region Mitt: +65% risk surge due to sudden sub-zero freeze after snowfall"*).
  * **Historical Incident Heatmap:** Scatter/cluster layer showing historical hotspots under matching weather conditions.
* **Deployment Options:**
  * Primary: Streamlit application running locally or deployed on Streamlit Cloud.
  * Recruiter-Friendly Static Mode: A static HTML export (`folium.Map.save("index.html")`) viewable directly via GitHub Pages or GitHub repository preview.
* **Stream features if running live**
  Eg temperature reading, any police reports w traffic incidents etc. In a feed. Probably possible to add to be seen if in running mode, rather than in the static version in github readme or github webpage. The feature can still be explained and shown statically.
---

## 6. Development Directives & Strict TDD Policy
* **Testing Framework:** `pytest`.
* **Fast-Feedback Testing:**
  * Unit tests must run locally and not depend on live external network APIs.
  * Use `unittest.mock` or `pytest-mock` for API responses (SMHI/Polisen) and database connectors.
* **Regression Protection:**
  * When adding a new data parser, transformation logic, or feature extractor, write the corresponding unit test simultaneously.
  * Run the test suite before submitting code modifications.
  * Test execution results, pass/fail counts, duration, and regression node IDs are automatically audited to SQLite (`test_runs` table in `data/ingestion_metadata.db`) via the `pytest_sessionfinish` hook in `tests/conftest.py`. Inspect via `python -m tests.log_reporter`.
* **Idempotency:** Ingestion scripts must deduplicate incident IDs so backfilling or re-running does not corrupt downstream count metrics.

---

## 7. Context Management & Living Documentation
* **Continuous Documentation:** Maintain context files iteratively to preserve project state across sessions.
* **Root README.md:** Update this file regularly to reflect the current deployment status, active ports, environment startup instructions, and a checklist of completed versus pending milestones.
* **Section-Level Documentation:** Include a scoped `README.md` or `metadata.md` inside major subdirectories (`/dbt_project`, `/models`, `/mlops`, `/scripts`, `/ingestion`) defining local directory architecture, execution commands, and isolated dependencies.
* **Architectural Decision & Bug Logging:** Record non-trivial environment solutions (especially WSL/Docker networking, port-forwarding workarounds, and schema evolution rules) in an `ARCHITECTURE_DECISIONS.md` or dedicated troubleshooting log to prevent repeating regression paths.

## 8. Agent Behavioral & Operational Guardrails

* **Instruction File Mutation Lock:** **CRITICAL:** Do not modify or rewrite `.md` instruction or blueprint files (including `AGENT_INSTRUCTIONS.md`) unless explicitly commanded to do so, or when a newly approved milestone requires reflecting updated baseline state.
* **Anti-Looping & Escalation Threshold:** If a unit test fails three consecutive times, or if a bug resolution path loops across two attempts, stop immediately and ask for user clarification. Never alter passing assertions, lower quality gates, or loosen test tolerances just to force a green build.
* **TDD Verification Sequencing:** When implementing a new feature, write the unit test first and execute it to confirm it fails on missing implementation. Do not author production code or fabricate mocked shims until the failing test structure is established.
* **Deterministic & Explicit Commands:** Output exact, reproducible terminal commands for all workflows and diagnostics (e.g., `pytest tests/test_polisen_fetcher.py -v --maxfail=1`) rather than generic instructions.
* **Zero-Credential Logging:** Never log, echo, commit, or hardcode API keys, service passwords, or connection strings into repository files or test suites. Always source secrets through environment variables (e.g., `os.getenv("POLISEN_API_KEY")`) and supply a sanitized `.env.example` file.
* **Domain Vocabulary & Translation Integrity:** Enforce strict naming conventions between Swedish data feeds and English data models[cite: 1]:
  * `län` $\rightarrow$ `county` / `region`
  * `kommun` $\rightarrow$ `municipality`
  * `Trafikolycka` $\rightarrow$ `traffic_accident`
  * `Trafikhinder` $\rightarrow$ `traffic_hazard`
  * Keep raw payload fields preserved in staging, while translating feature and dimension names in intermediate and mart models[cite: 1].

## 9. Git.

* Save a little status file on last commit- message. What was done, what issues arose, how were they solved, what can be improved, what still needs to be done, and commit somewhat often, eg 2-3 hour intervals or so. Or more often if big changes were made.