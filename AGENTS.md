# Agent Navigation & Operating Instructions

## 1. Project Identity & Objective
* **Repository:** `AndreasAAR/traffic_accident_predictor` (Swedish Traffic Incident Risk & Weather Forecast Lakehouse)
* **Goal:** End-to-end analytical data platform predicting regional road incident probabilities across Sweden based on SMHI meteorological forecasts. Designed as a decision-support prototype for emergency services (*Räddningstjänsten*, *Polisen*, *Ambulans*).
* **Execution Environment:** Windows local machine (native Python 3.11 environment / WSL2).
* **Architecture Philosophy:** Lightweight local lakehouse (DuckDB + dbt-duckdb + local Parquet/JSON lake + native OS Task Scheduler + local SQLite for MLflow & ingestion audit). Zero heavy 24/7 background daemons.

---

## 2. Quick Navigation Hub (Overhead Maps in `specs/`)

Start here for fast system orientation. Do not re-explore the codebase from scratch:

| File | What It Contains | When to Read It |
| :--- | :--- | :--- |
| [`specs/ARCHITECTURE.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/specs/ARCHITECTURE.md) | High-level lakehouse architecture, data flow diagram, subsystem boundaries, dependency rules, and extension points. | When designing new features, changing subsystem boundaries, or understanding end-to-end flow. |
| [`specs/CODEMAP.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/specs/CODEMAP.md) | Actionable inventory of directories, key files, classes, entry points, and test mapping. | Before creating or modifying files to find existing functionality and matching tests. |
| [`specs/DECISIONS.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/specs/DECISIONS.md) | Architectural Decision Records (ADRs) explaining key design choices and trade-offs. | When questioning why something was built a certain way (e.g. County centroids, DuckDB, `snow1g`). |
| [`specs/GUIDELINES.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/specs/GUIDELINES.md) | Development guidelines, maintenance protocol for maps, TDD rules, and coding standards. | For repository maintenance rules, commit guidelines, and code quality expectations. |
| [`specs/roadmap.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/specs/roadmap.md) | Project milestones, completed tasks, and active next steps. | To see what tasks are completed and what needs to be worked on next. |
| [`specs/model_specs.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/specs/model_specs.md) | Mathematical formulation, feature store design, Poisson loss, and evaluation metrics. | When implementing or evaluating machine learning models. |
| [`specs/analysis_design.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/specs/analysis_design.md) | Model selection rationale, 4-layer anti-leakage defense, and SHAP explainability. | When refining validation strategy, hyperparameter tuning, or preventing data leakage. |

---

## 3. Two-Tier Documentation Architecture
To prevent the overhead maps in `specs/` from becoming bloated and hard to scan:
1. **Tier 1 (Overhead Maps in `specs/`):** Kept slim and focused on cross-cutting architecture, symbols, decisions, and roadmaps.
2. **Tier 2 (Scoped Module READMEs):** Each functional directory maintains detailed, localized technical notes:
   * [`ingestion/README.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/README.md) — Fetcher behaviors, deduplication logic, and Task Scheduler commands.
   * [`dbt_project/README.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/dbt_project/README.md) — Staging/intermediate/mart schemas and dbt-duckdb execution commands.
   * [`models/README.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/models/README.md) — ML features, LightGBM parameters, and Poisson loss setup.
   * [`mlops/README.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/mlops/README.md) — MLflow server config, SHAP leakage sentinels, and drift tracking.
   * [`scripts/README.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/scripts/README.md) — Pipeline runner design, task scheduling, and PowerShell scripts.
   * [`visualization/README.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/visualization/README.md) — Streamlit UI controls and Folium static HTML map export.
   * `data/<source>/metadata.json` & `metadata.md` — Machine-readable SLA/freshness contracts and human-readable API quirks.

---

## 4. Exploration & Working Protocol for Agents
1. **Consult Navigation First:** Check [`specs/CODEMAP.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/specs/CODEMAP.md) to locate the relevant files and tests.
2. **Read Scoped Module Documentation:** Open `<module>/README.md` for local contracts before modifying or authoring code in that module.
3. **Inspect the Smallest Sufficient Set of Files:** Never read or explore the entire codebase unless requested. Focus directly on the targeted files.
4. **Mandatory Documentation Synchronization:** When code is added, moved, or restructured:
   * Update [`specs/CODEMAP.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/specs/CODEMAP.md) with new symbols and matching test paths.
   * Update the local `<module>/README.md` with subsystem-specific details.
   * If a non-trivial architectural choice or trade-off was made, record an ADR in [`specs/DECISIONS.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/specs/DECISIONS.md).

---

## 5. Core Behavioral Guardrails & Quality Standards
* **Strict Test-Driven Discipline (TDD):**
  * Author or run corresponding unit tests in `tests/` before marking tasks complete.
  * Tests must run locally without live network access (mock SMHI, Polisen, SCB APIs).
  * Every `pytest` run is automatically audited to SQLite `test_runs` in [`data/ingestion_metadata.db`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/data/ingestion_metadata.db). Inspect with `python -m tests.log_reporter`.
* **Idempotency & Deduplication:**
  * Ingestion and transformation steps must be strictly idempotent and safe to re-run.
* **No Synthetic Domain Data:**
  * Never invent or hardcode mock accident counts. Use real Swedish open data feeds or the manual drop pattern (`data/raw_manual/`).
* **Zero Secrets in Code:**
  * Never commit API keys or connection secrets. Use environment variables.
* **Domain Naming Integrity:**
  * Preserve English snake_case in feature models (`county`, `municipality`, `traffic_accident`, `traffic_hazard`).

---

## 6. Primary Validation Commands

```bash
# Run all unit tests with automated SQLite audit
python -m pytest tests -q

# Inspect test history and failure node IDs
python -m tests.log_reporter --limit 5

# Check ingestion source freshness and SLAs
python -m ingestion.source_registry
```
