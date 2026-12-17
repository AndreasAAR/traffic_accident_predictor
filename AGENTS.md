# Agent Navigation & Operating Instructions

## 1. Project Identity & Objective
* **Repository:** `AndreasAAR/traffic_accident_predictor` (**Swedish Regional Traffic Incident Predictor** — formerly weather-only framing; see **ADR-013**)
* **Goal:** End-to-end analytical data platform predicting **all-cause regional traffic incident risk** across Sweden's 21 counties ($T+1$ to $T+10$ days), decomposing expected risk across **4 pillars**: (1) Regional Exposure & Multi-Class Fleet Mix, (2) Swedish Mobility & Calendar Dynamics, (3) County-Latitude Daylight & Twilight, and (4) SMHI Meteorological Hazards as a conditional multiplier — plus Polisen full-article vehicle-type & severity profiling. Designed as a decision-support prototype for emergency services (*Räddningstjänsten*, *Polisen*, *Ambulans*).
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
2. **Tier 2 (Scoped Module Micro-Specs):** Each functional directory maintains its own localized micro-spec suite to keep `specs/` tidy while making individual modules easy to explore:
   * `<module>/mission.md` — Scope, objectives, and domain boundaries.
   * `<module>/ARCHITECTURE.md` — Detailed component blueprints and internal data flows.
   * `<module>/CODEMAP.md` — Localized inventory of files, symbols, entry points, and test mappings.
   * `<module>/DECISIONS.md` — Subsystem-specific Architectural Decision Records (ADRs).
   * `<module>/roadmap.md` — Completed milestones and upcoming localized tasks.
   * `<module>/README.md` — Local hub linking directly to all 5 micro-specs and key CLI commands.
   * Scoped modules: [`ingestion/`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/README.md), [`dbt_project/`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/dbt_project/README.md), [`models/`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/models/README.md), [`mlops/`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/mlops/README.md), [`scripts/`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/scripts/README.md), [`visualization/`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/visualization/README.md), and [`tests/`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/tests/README.md).
   * Data source contracts: `data/<source>/metadata.json` & `metadata.md` — Machine-readable SLA/freshness contracts.

---

## 4. Exploration & Working Protocol for Agents
1. **Consult Navigation First:** Check [`specs/CODEMAP.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/specs/CODEMAP.md) to locate the relevant files and tests.
2. **Read Scoped Module Documentation:** Open `<module>/README.md` for local contracts before modifying or authoring code in that module.
3. **Inspect the Smallest Sufficient Set of Files:** Never read or explore the entire codebase unless requested. Focus directly on the targeted files.
4. **Mandatory Documentation & Public Showcase Synchronization:** When code, pipelines, data sources, or milestones change:
   * Update [`specs/CODEMAP.md`](specs/CODEMAP.md) with new symbols and matching test paths.
   * Update the local `<module>/README.md` with subsystem-specific details.
   * If a non-trivial architectural choice or trade-off was made, record an ADR in [`specs/DECISIONS.md`](specs/DECISIONS.md).
   * **Keep Public Showcase & Roadmap Current:** Update [`README.md`](README.md) (architecture diagram, data source inventory, telemetry/validation metrics, and key engineering lessons) so it never drifts behind `main`, and automatically check off completed items (`[x]`) in [`specs/roadmap.md`](specs/roadmap.md) and [`specs/portfolio_14_evenings.md`](specs/portfolio_14_evenings.md).

---

## 5. Core Behavioral Guardrails & Quality Standards
* **Strict Test-Driven Discipline (TDD):**
  * Author or run corresponding unit tests in `tests/` before marking tasks complete.
  * Tests must run locally without live network access (mock SMHI, Polisen, SCB APIs).
  * Every `pytest` run is automatically audited to SQLite `test_runs` in [`data/ingestion_metadata.db`](data/ingestion_metadata.db). Inspect with `python -m tests.log_reporter`.
* **Relative Links in Public Docs (Zero Local Paths):**
  * Never write local filesystem `file:///...` links inside `README.md`, `specs/roadmap.md`, or `specs/portfolio_14_evenings.md`. Always use relative repository paths so every link works on GitHub.com (enforced continuously by [`tests/test_docs_hygiene.py`](tests/test_docs_hygiene.py)).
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
