# MLOps Architecture & Tooling Ecosystem

## 1. Overview & Operational Philosophy

The MLOps layer transitions our traffic incident risk model from a static offline script into an automated, self-monitoring, and continuously improving operational service.

Because this project runs locally on personal/workstation hardware, all tools are selected for **lightweight resource consumption (< 200 MB RAM idle)**, **zero cloud dependency**, and **reproducibility**.

## Module Documentation Hub
* [`mlops/mission.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/mlops/mission.md) — Scope, MLOps objectives, and telemetry bounds.
* [`mlops/ARCHITECTURE.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/mlops/ARCHITECTURE.md) — Service lifecycle, MLflow local registry, Pydantic schemas, and drift sentinels.
* [`mlops/CODEMAP.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/mlops/CODEMAP.md) — Catalog of MLflow databases, schema models, and monitoring scripts.
* [`mlops/DECISIONS.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/mlops/DECISIONS.md) — Architectural decisions (SQLite MLflow, boundary schemas, 7-day drift alert).
* [`mlops/roadmap.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/mlops/roadmap.md) — Completed milestones and upcoming MLOps deliverables.

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                                MLOPS SERVICE LIFECYCLE                                 │
└────────────────────────────────────────────────────────────────────────────────────────┘

  [Data Ingestion Daemons] ──► [Feature Store & Validation] ──► [Inference & Serving]
             │                                                           │
             ▼                                                           ▼
  [Ground Truth Verification] ◄── [Drift & Performance Monitor] ◄── [Predictions Log]
             │
             ▼
  [Automated Model Retraining] ──► [MLflow Registry Audit]
```

---

## 2. Core MLOps Tooling Stack

| MLOps Pillar | Selected Tool | Why Selected | Laptop Resource Footprint |
| :--- | :--- | :--- | :--- |
| **Experiment Tracking & Registry** | **MLflow** | Industry-standard metric/model logging; backed by local SQLite; zero SaaS accounts needed. | ~50 MB RAM; instant launch. |
| **Model Explainability & Auditing** | **SHAP (`TreeExplainer`)** | Fast polynomial-time Shapley values; automated feature leakage detection; waterfall plots. | In-process execution (< 100 ms). |
| **Feature Validation & Schemas** | **Pydantic** | Validates incoming SMHI forecasts and Polisen payloads against strict boundary schemas. | Zero overhead; pure Python. |
| **Model Monitoring & Drift** | **Evidently AI & SQLite** | Tracks Population Stability Index (PSI), distribution shift in weather, and rolling Poisson deviance. | Periodic batch runs (< 2 sec). |
| **Orchestration & Scheduling** | **Custom Python runner + Windows Task Scheduler** | Task Scheduler starts `scripts/run_daily_pipeline.py` (daily 06:00, `StartWhenAvailable`); the runner handles ordering, retries and catch-up, then exits. See `scripts/README.md`. | 0 MB overhead (OS native). |
| **Serving & Decision Support** | **Streamlit & Folium** | Interactive UI with forward-looking timeline slider + static HTML map export for GitHub Pages. | ~80 MB RAM when running. |

---

## 3. Tool Details & Implementation Blueprints

### 3.1 Experiment Tracking & Registry: MLflow
MLflow tracks all hyperparameter tuning, model artifacts, feature importance matrices, and evaluation metrics.
* **Storage Backend:** Local SQLite database (`mlops/mlflow.db`).
* **Artifact Root:** Local directory (`mlops/artifacts/`).
* **CLI Launch Command:**
  ```bash
  mlflow server --backend-store-uri sqlite:///mlops/mlflow.db --default-artifact-root ./mlops/artifacts --port 5000
  ```
* **Logged Artifacts:**
  * Model binary (`model.pkl` / LightGBM text model).
  * Feature importance table (Gain & Split).
  * SHAP Summary plot (`shap_summary.png`).
  * Train/Test Poisson deviance and RMSE.

### 3.2 Explainability & Leakage Sentinel: SHAP
Wired directly into the model training and evaluation script:
* **Pre-Deployment Leakage Gate:**
  ```python
  import shap

  explainer = shap.TreeExplainer(model)
  shap_values = explainer.shap_values(X_val)

  # Check: Does any single feature dominate more than 65% of attribution?
  mean_abs_shap = np.abs(shap_values).mean(axis=0)
  proportions = mean_abs_shap / mean_abs_shap.sum()

  if np.max(proportions) > 0.65:
      leaking_col = X_val.columns[np.argmax(proportions)]
      raise ValueError(f"CRITICAL LEAKAGE DETECTED: Feature '{leaking_col}' accounts for {np.max(proportions):.1%} of attribution!")
  ```

### 3.3 Data Quality & Schema Enforcement: Pydantic
Validates raw incoming data before it enters the feature store:
* **SMHI Forecast Validator:** Ensures temperature is within $[-50^\circ\text{C}, +50^\circ\text{C}]$, precipitation category $\in [0, 6]$, and wind gusts $\ge 0$.
* **Polisen Event Validator:** Ensures coordinates map to Swedish bounding box ($[55.0, 69.5]^\circ\text{N}$, $[10.5, 24.5]^\circ\text{E}$) and timestamp is valid ISO format.

### 3.4 Monitoring & Drift Detection: Evidently AI + SQLite
Integrated into `data/ingestion_metadata.db` under the `model_metrics` table:
* **Data Drift:** Evaluates weather feature distribution shifts between seasons (e.g. October frost transition vs. August summer baseline).
* **Concept Drift (Model Degradation):** Tracks rolling 7-day Poisson Deviance. If error spikes beyond $2.5\times$ historical baseline, triggers a retrain alert.

---

## 4. Daily Operational Flow (Inference & Validation)

```mermaid
sequenceDiagram
    autonumber
    actor Scheduler as Task Scheduler (Daily 06:00)
    participant SMHI as SMHI Ingestion
    participant Model as LightGBM Predictor
    participant Serving as Streamlit / Map
    participant Polisen as Polisen Ingestion (Day T+1)
    participant Monitor as MLOps Drift Monitor
    participant Registry as MLflow Registry

    Note over Scheduler, Serving: Day T (06:00 AM) - Batch Inference
    Scheduler->>SMHI: Ingest fresh 10-day forecast
    SMHI-->>Model: Feed 21 County forecast matrices
    Model->>Model: Compute Halka & weather risk features
    Model->>Serving: Update predicted county risk tiers & incident counts
    Model->>Registry: Log prediction snapshot (run_id: pred_YYYY_MM_DD)

    Note over Scheduler, Registry: Day T+1 (06:30 AM) - Ground Truth Validation
    Scheduler->>Polisen: Ingest actual police accident records for Day T
    Polisen-->>Monitor: Feed realized incident counts
    Monitor->>Monitor: Compute realized Poisson Deviance & Risk Tier Recall
    Monitor->>Registry: Log evaluation metrics to MLflow
    
    alt Metric Degradation / Drift Detected
        Monitor->>Model: Trigger automated retrain with expanded historical window
        Model->>Registry: Register new model version (tag: production_candidate)
    end
```

---

## 5. Setup & Installation Guide

To configure the MLOps tooling locally without bloat:

```bash
# 1. Install core MLOps dependencies
pip install mlflow shap evidently pydantic scikit-learn lightgbm

# 2. Initialize local MLflow metadata store
python -c "import os; os.makedirs('mlops/artifacts', exist_ok=True)"

# 3. Verify MLflow launch
mlflow server --backend-store-uri sqlite:///mlops/mlflow.db --default-artifact-root ./mlops/artifacts --port 5000
```
