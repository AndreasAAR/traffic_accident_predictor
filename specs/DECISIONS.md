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
