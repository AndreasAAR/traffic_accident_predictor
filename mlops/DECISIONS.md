# MLOps Subsystem Architectural Decisions (`mlops/`)

## ADR-MLO-001: Local SQLite MLflow Store over Hosted SaaS Platforms
* **Status:** Accepted
* **Context:** Managing experiment tracking and model registration typically involves cloud platforms (Weights & Biases, Databricks, Neptune) requiring API tokens and cloud latency.
* **Decision:** Use a local SQLite database (`mlops/mlflow.db`) and local artifact store (`mlops/artifacts/`) managed by open-source MLflow.
* **Rationale:** Keeps the lakehouse 100% reproducible offline, eliminates vendor dependencies, and operates with zero cloud costs.

---

## ADR-MLO-002: Pydantic Boundary Schemas at Ingestion Gates
* **Status:** Accepted
* **Context:** Upstream open data APIs occasionally return malformed payloads, out-of-range sensor readings, or schema changes without notice.
* **Decision:** Validate incoming SMHI and Polisen feeds against strict Pydantic schemas before writing to lake storage.
* **Rationale:** Fails early on corrupt data, preventing model poisoning or silent downstream feature generation crashes.

---

## ADR-MLO-003: 7-Day Rolling Poisson Deviance Drift Trigger
* **Status:** Accepted
* **Context:** Traffic behavior drifts seasonally (e.g. onset of first winter snow vs. mid-winter driving adaptation).
* **Decision:** Track rolling 7-day Poisson deviance against ground-truth incident records. If deviance spikes beyond $2.5\times$ baseline, flag an alert and trigger an automated retrain candidate run.
* **Rationale:** Ensures model degradation is detected proactively rather than discovered retrospectively.
