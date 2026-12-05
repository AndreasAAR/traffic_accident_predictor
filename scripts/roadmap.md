# Automation & Orchestration Subsystem Roadmap (`scripts/`)

## Completed Milestones
- [x] Implemented [`scripts/setup_task.ps1`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/scripts/setup_task.ps1) registering repeating 2-hour Polisen fetcher task in Windows Task Scheduler via WSL.
- [x] Implemented [`scripts/schedule_smhi_forecast.ps1`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/scripts/schedule_smhi_forecast.ps1) registering 3-hour repeating SMHI NWP forecast snapshot task.
- [x] Configured battery and startup resilience flags (`StartWhenAvailable`, `AllowStartIfOnBatteries`).

## In Progress / Active
- [ ] Implement master runner `scripts/run_daily_pipeline.py` with sequential step execution:
  - Step 1: Missing day detection via SQLite.
  - Step 2: Fresh ingestion (SMHI + Polisen).
  - Step 3: `dbt run` and `dbt test` in DuckDB.
  - Step 4: Batch model scoring (`models/inference.py`).
  - Step 5: Ground-truth validation & drift evaluation.

## Planned Improvements
- [ ] Implement `scripts/run_ground_truth_eval.py` for dedicated MLOps drift reporting.
- [ ] Consolidate overlapping tasks (`schedule_polisen_fetcher.ps1` vs `setup_task.ps1`).
- [ ] Add Windows desktop toast notification upon critical pipeline failure.
