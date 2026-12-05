# MLOps Subsystem Architecture (`mlops/`)

## 1. Operational Lifecycle Architecture

The MLOps layer connects training, inference, and ground truth feedback into a self-monitoring closed loop:

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                                MLOPS SERVICE LIFECYCLE                                 │
└────────────────────────────────────────────────────────────────────────────────────────┘

  [Data Ingestion Daemons] ──► [Feature Store & Pydantic Gates] ──► [Batch Inference Serving]
             │                                                                │
             ▼                                                                ▼
  [Ground Truth Verification] ◄── [Drift & Performance Monitor] ◄─── [Predictions Log]
             │
             ▼
  [Automated Model Retraining] ──► [MLflow Registry Audit (mlflow.db)]
```

---

## 2. Component Architecture

1. **Local Experiment Tracking & Registry:**
   * **Backend Store:** Local SQLite database (`mlops/mlflow.db`).
   * **Artifact Store:** Local directory (`mlops/artifacts/`).
   * **Tracked Entities:** LightGBM binary models, training/validation deviance, RMSE, MAE, feature importance rankings, and SHAP summary plots.

2. **Data Validation & Boundary Schemas:**
   * Implemented using **Pydantic** models.
   * Validates physical bounds on incoming SMHI parameters ($T_{\text{air}} \in [-50, +50]^\circ\text{C}$, $\text{pcat} \in [0, 6]$, $\text{gust} \ge 0$) and Polisen coordinates within the Swedish bounding box ($[55.0, 69.5]^\circ\text{N}$, $[10.5, 24.5]^\circ\text{E}$).

3. **Drift Monitoring & Health Sentinels:**
   * Powered by **Evidently AI** and SQLite tables (`model_metrics`, `drift_logs` in `data/ingestion_metadata.db`).
   * Tracks seasonal weather feature shift (e.g., October freezing transitions vs. summer baselines) and triggers alerts if 7-day rolling Poisson deviance spikes beyond $2.5\times$ baseline.

---

## 3. Storage & Resource Footprint

* **Idle Memory:** 0 MB (runs on-demand).
* **MLflow UI Server:** ~50 MB RAM when launched locally.
* **Storage Footprint:** Compact SQLite file (<10 MB) and localized model artifacts.
