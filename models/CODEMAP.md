# Predictive Modeling Subsystem Code Map (`models/`)

## 1. Module File & Symbol Catalog

| File Path | Role | Key Functions / Classes | Evaluation / Test Mapping |
| :--- | :--- | :--- | :--- |
| [`feature_store.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/models/feature_store.py) | Training matrix assembly | `build_training_matrix()`, `compute_exposure_offsets()`, `extract_lags()` | Validated against `mart_county_risk_daily` |
| [`train_predictor.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/models/train_predictor.py) | Model fitting & MLflow logging | `train_lgbm_poisson()`, `train_poisson_glm()`, `log_model_artifacts()` | Logs to [`mlops/mlflow.db`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/mlops/README.md) |
| [`evaluate.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/models/evaluate.py) | Metric calculation | `compute_poisson_deviance()`, `evaluate_risk_tiers()`, `compute_severe_recall()` | Tested on out-of-time test partitions |
| [`leakage_sentinel.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/models/leakage_sentinel.py) | Tree SHAP anti-leakage audit | `audit_feature_attribution()`, `assert_leakage_bounds()` | Aborts pipeline if attribution $>65\%$ |
| [`inference.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/models/inference.py) | 10-day forward risk scoring | `score_10d_forecast()`, `map_percentile_tiers()`, `export_predictions_json()` | Outputs JSON payload for Streamlit & Folium |

---

## 2. Production Hyperparameters

```python
# LightGBM Production Poisson Setup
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

---

## 3. CLI Execution Cheatsheet

```bash
# Build feature matrix
python models/feature_store.py

# Train Poisson models & log to MLflow
python models/train_predictor.py

# Run batch inference on 10-day forecasts
python models/inference.py --output data/predictions/latest_risk.json
```
