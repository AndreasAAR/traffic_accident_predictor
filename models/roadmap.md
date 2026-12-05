# Predictive Modeling Subsystem Roadmap (`models/`)

## Completed Milestones
- [x] Defined mathematical formulation for Poisson loss with exposure offsets.
- [x] Defined 4-tier localized empirical percentile risk mapping ($P_{50}, P_{75}, P_{90}$).
- [x] Specified Tree SHAP anti-leakage defense and attribution ceiling ($<65\%$).
- [x] Established LightGBM baseline hyperparameters for count data.
- [x] Implemented [`models/feature_store.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/models/feature_store.py) querying DuckDB marts and extracting exposure offsets.
- [x] Implemented [`models/evaluate.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/models/evaluate.py) computing out-of-time Poisson deviance, RMSE, MAE, empirical risk tiering, and Macro-F1.
- [x] Implemented [`models/train_predictor.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/models/train_predictor.py) fitting LightGBM Poisson regressor with exposure offsets and secondary GLM baseline.
- [x] Implemented [`models/inference.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/models/inference.py) scoring 10-day forward NWP forecasts into JSON predictions.

## Planned Improvements
- [ ] Implement `models/leakage_sentinel.py` with automated pipeline halting on attribution anomalies (>65%).
- [ ] Add rolling actuals vs. predictions scoreboard per county for stakeholder trust and recruiter showcase.
- [ ] Wire MLflow run logging backed by local SQLite (`mlops/mlflow.db`).
