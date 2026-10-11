# Predictive Modeling & Machine Learning (`models/`)

## 1. Overview & Purpose
This module contains feature engineering pipelines, model training routines, inference scoring, and explainability sentinels for the Swedish Traffic Incident Forecaster.

Models predict incident counts and risk tiers across Sweden's 21 counties using Poisson loss formulations to accommodate non-negative, right-skewed count data.

---

## 2. Key Components & Scripts

| Script / Component | Role & Functionality |
| :--- | :--- |
| `feature_store.py` | Assembles the 21-county training matrix, joining weather signals (*halka*, snow rates) with vehicle exposure offsets. |
| `train_predictor.py` | Fits **LightGBM Poisson Regressor** and **Poisson GLM**; logs metrics, artifacts, and parameters to MLflow (`mlops/mlflow.db`). |
| `evaluate.py` | Computes Poisson deviance, RMSE, MAE, risk tier Macro-F1, and severe incident recall on out-of-time test partitions. |
| `leakage_sentinel.py` | Automated SHAP attribution audit; fails deployment if any feature claims $> 65\%$ attribution or if lookahead leakage is detected. |
| `inference.py` | Consumes incoming 10-day SMHI forecasts (`snow1g`) and generates predicted county risk tiers for dashboard consumption. |

---

## 3. Core Hyperparameters & Guidelines

```python
# LightGBM Production Hyperparameters
LGBM_PARAMS = {
    "objective": "poisson",
    "learning_rate": 0.03,
    "max_depth": 4,
    "num_leaves": 15,
    "min_child_samples": 20,
    "subsample": 0.8,
    "colsample_bytree": 0.8,
    "random_state": 42
}
```
Obs, build on the params to figure out optimal ones for accuracy. Pipeline framework or similar can be used to test neatly.

* **Target Variable:** Acute police incident dispatches (`Trafikolycka`, `Trafikhinder`) per county per day.
* **Exposure Offset:** $\log(\text{Registered Passenger Cars})$ included as an offset term.
* **Validation Strategy:** `TimeSeriesSplit` with a 24h embargo gap. Never use random $K$-fold splits.
