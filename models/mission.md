# Predictive Modeling Subsystem Mission & Scope (`models/`)

## 1. Mission Statement
The **Predictive Modeling Subsystem** delivers statistically sound, interpretable, and production-ready traffic incident forecasts across Sweden's 21 counties. It formulates road risk as a Poisson process, incorporating vehicle exposure offsets and non-linear meteorological hazard indicators, while enforcing strict anti-leakage defenses.

---

## 2. Core Objectives
1. **Accurate Count Prediction:** Model non-negative, right-skewed daily traffic incident counts using Poisson deviance loss (`objective="poisson"`) via LightGBM and Poisson GLMs.
2. **Exposure Normalization:** Incorporate $\log(\text{Registered Passenger Cars}_i)$ as an exposure offset, separating intrinsic traffic density from weather-induced risk multipliers.
3. **Operational Risk Tiering:** Translate continuous expected incident counts $\hat{y}_{i,t}$ into actionable, 4-tier risk categories (🟢 Low, 🟡 Moderate, 🟠 High, 🔴 Severe) calibrated to each county's empirical percentiles ($P_{50}, P_{75}, P_{90}$).
4. **Automated Anti-Leakage Gates:** Enforce `TimeSeriesSplit` cross-validation with a 24h embargo buffer and Tree SHAP attribution sentinels to guarantee zero future-lookahead bias.
5. **Fast Batch Inference:** Generate 10-day forward incident risk projections in $<50$ milliseconds per cycle for interactive map rendering.

---

## 3. Boundary & Non-Goals
* **In Scope:** Feature store assembly, LightGBM Poisson regressor, Poisson GLM baseline, model evaluation, SHAP explainability audits, and batch inference scoring.
* **Out of Scope:** SQL transformations (handled by [`dbt_project/`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/dbt_project/README.md)) and dashboard presentation (handled by [`visualization/`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/visualization/README.md)).
