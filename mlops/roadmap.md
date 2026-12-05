# MLOps Subsystem Roadmap (`mlops/`)

## Completed Milestones
- [x] Defined local SQLite-backed MLflow architecture and directory structure.
- [x] Specified Tree SHAP attribution audit logic and leakage threshold ($<65\%$).
- [x] Defined metrics collection schema (`fetch_logs`, `test_runs` in `data/ingestion_metadata.db`).

## In Progress / Active
- [ ] Implement Pydantic schema models for incoming SMHI point forecasts and Polisen dispatches.
- [ ] Implement `mlops/monitor.py` utilizing Evidently AI for weather feature distribution drift tracking.

## Planned Improvements
- [ ] Automated model registry promotion gate: compare challenger model out-of-time Poisson deviance against baseline before updating `model.pkl`.
- [ ] Automated notification script alerting on severe prediction degradation.
- [ ] SQLite schema migrations for `mlflow.db` and `ingestion_metadata.db`.
