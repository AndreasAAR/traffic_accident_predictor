# Project Guidelines & Repository Navigation Rules

## 1. Purpose & Documentation Architecture
The objective of this documentation system is to maintain an accurate, high-speed, searchable understanding of the repository. This enables developers and AI agents to locate existing functionality, understand architectural intent, and implement new features without repeatedly exploring or re-indexing the entire codebase.

We employ a **Two-Tier Documentation Hierarchy**:
1. **Tier 1: High-Level Overhead Maps (`specs/`)**
   - Slim, concise, and optimized for fast scanning.
   - Focus on boundaries, data flow, key entry points, and cross-cutting decisions.
2. **Tier 2: Scoped Module READMEs (`<module>/README.md` & `data/*/metadata.md`)**
   - Detailed, localized technical context stored directly in each module directory (`ingestion/`, `dbt_project/`, `models/`, `mlops/`, `scripts/`, `visualization/`).
   - Keeps overhead maps from bloating while providing complete reference documentation when working inside a specific module.

---

## 2. Core Repository Maps (Overhead Layer in `specs/`)
Maintain the following canonical files in `specs/` (and root `AGENTS.md`):

* [`AGENTS.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/AGENTS.md) — Root entry point for AI agents: repository navigation, core guardrails, exploration protocol, and maintenance instructions.
* [`specs/ARCHITECTURE.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/specs/ARCHITECTURE.md) — High-level architecture, module responsibilities, dependency directions, lakehouse data flows, and primary execution lifecycles.
* [`specs/CODEMAP.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/specs/CODEMAP.md) — Actionable code map: key directories, files, functions, classes, entry points, matching unit tests, and feature extension locations.
* [`specs/DECISIONS.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/specs/DECISIONS.md) — Architectural Decision Records (ADRs): rationale, constraints, trade-offs, and reasons for non-obvious design choices.
* [`specs/roadmap.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/specs/roadmap.md) — Project milestones, phases, and active progress tracking.
* [`specs/model_specs.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/specs/model_specs.md) & [`specs/analysis_design.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/specs/analysis_design.md) — Mathematical formulations, feature store specifications, and anti-leakage modeling designs.

---

## 3. Scoped Module Documentation (Localized Layer)
To prevent overhead files from becoming bloated and hard to scan:
* Every functional directory (`ingestion/`, `dbt_project/`, `models/`, `mlops/`, `scripts/`, `visualization/`) must maintain a scoped [`README.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/README.md).
* Each dataset folder in `data/<source>/` must maintain:
  * `metadata.json`: Machine-readable SLA, schedule, and backfill configuration (queried via [`ingestion/source_registry.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/ingestion/source_registry.py)).
  * `metadata.md`: Human-readable notes on source schema, quirks, encoding, and API peculiarities.
* Keep module READMEs updated whenever you add or modify functionality within that module.

---

## 4. Mandatory Maintenance Rules (After Code Changes)
Whenever code is added, removed, moved, or restructured:
1. **Identify Affected Maps:** Determine whether the change affects overhead navigation ([`specs/CODEMAP.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/specs/CODEMAP.md)), system architecture ([`specs/ARCHITECTURE.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/specs/ARCHITECTURE.md)), key design decisions ([`specs/DECISIONS.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/specs/DECISIONS.md)), or the local module README.
2. **Synchronize Immediately:** Update the relevant documentation in the same working cycle/commit as the code change.
3. **Verify Links and Symbols:** Ensure all referenced file paths, symbol names, and command flags exist and resolve correctly.
4. **Remove Dead References:** Clean up mentions of deleted, renamed, or obsolete files and tools.
5. **Do Not Bloat for Trivial Edits:** Do not modify high-level maps for internal refactors that do not affect module boundaries, entry points, or test mapping.

---

## 5. Repository Exploration Protocol (Agent Workflow)
Before authoring or modifying code:
1. **Consult Navigation First:** Read [`AGENTS.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/AGENTS.md) and [`specs/CODEMAP.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/specs/CODEMAP.md) to locate relevant components and tests.
2. **Read Scoped Module README:** Open the `<module>/README.md` for deep context on that subsystem's contracts, parameters, and design nuances.
3. **Inspect the Minimal File Set:** Inspect only the specific files required to understand and execute the task. Avoid broad sweeps or re-indexing already documented functionality.
4. **Reuse Established Patterns:** Follow existing abstractions, data structures, and logging patterns (e.g. SQLite logging in [`data/ingestion_metadata.db`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/data/ingestion_metadata.db)).
5. **Verify Against Source Code:** If documentation appears stale or inconsistent with code, verify against current source code and unit tests. Treat active code and passing tests as authoritative.

---

## 6. Development, Testing & Operational Standards
* **Strict Test-Driven Discipline (TDD):**
  * When authoring new functionality, write the unit test first or concurrently in `tests/`.
  * Unit tests must execute fast, run locally, and never depend on live network APIs (mock all external HTTP calls and remote databases).
  * Every test run is automatically tracked and logged to the SQLite database `data/ingestion_metadata.db` under table `test_runs` via `tests/conftest.py`. Inspect test history with `python -m tests.log_reporter`.
* **Idempotency & Safe Deduplication:**
  * All ingestion scripts and data pipelines must be safe to re-run without creating duplicate rows or corrupting analytical aggregates.
* **No Synthetic Domain Data:**
  * Never invent or hardcode mock accident numbers or fake regional counts to bypass ingestion. Use manual drop patterns (`data/raw_manual/`) when automated extraction is impossible.
* **Zero Secrets in Code:**
  * Never hardcode API keys or credentials. Use environment variables with a clean `.env.example` template.
* **Swedish to English Modeling Conventions:**
  * Standardize external Swedish entities into clean English domain terms (`län` $\rightarrow$ `county`, `kommun` $\rightarrow$ `municipality`, `Trafikolycka` $\rightarrow$ `traffic_accident`, `Trafikhinder` $\rightarrow$ `traffic_hazard`).