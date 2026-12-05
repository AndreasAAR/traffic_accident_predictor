# MLOps Subsystem Mission & Scope (`mlops/`)

## 1. Mission Statement
The **MLOps Subsystem** provides robust, continuous operationalization, experiment tracking, model registry management, data contract validation, and drift monitoring. It operates with zero cloud lock-in and a lightweight footprint (<200 MB RAM idle) suitable for local laptop execution.

---

## 2. Core Objectives
1. **Local Experiment Tracking & Registry:** Log parameters, metrics, model binaries, and SHAP plots to a local SQLite-backed MLflow instance (`mlops/mlflow.db`).
2. **Runtime Data Quality Gates:** Enforce strict Pydantic schemas on external API payloads to stop corrupt, out-of-bounds, or schema-mutated data at the lake boundary.
3. **Automated Drift & Health Auditing:** Track Population Stability Index (PSI) and 7-day rolling Poisson deviance using Evidently AI and SQLite to detect weather distribution shifts and model degradation.
4. **Automated Retraining Alerts:** Flag models when rolling prediction errors exceed $2.5\times$ historical baselines.
5. **Zero Cloud Maintenance:** Run entirely in local storage and in-process Python with zero SaaS subscription dependencies.

---

## 3. Boundary & Non-Goals
* **In Scope:** MLflow SQLite registry, Pydantic schemas, Evidently drift reporting, SHAP attribution checks, and metric tracking.
* **Out of Scope:** Model hyperparameter training algorithms (handled by [`models/`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/models/README.md)) and OS process scheduling (handled by [`scripts/`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/scripts/README.md)).
