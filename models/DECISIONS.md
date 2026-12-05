# Predictive Modeling Subsystem Architectural Decisions (`models/`)

## ADR-MOD-001: Poisson Loss over Ordinary Least Squares (OLS) / MSE
* **Status:** Accepted
* **Context:** Incident counts $y \in \{0, 1, 2, \dots\}$ are non-negative, discrete, and right-skewed. OLS assumes constant variance and Gaussian errors, producing negative predictions and poor fit on count tails.
* **Decision:** Standardize on Poisson deviance loss (`objective="poisson"`) in LightGBM and Poisson GLM.
* **Rationale:** Poisson deviance naturally penalizes relative percentage errors across low- and high-frequency regimes and guarantees non-negative predicted rates $\hat{y} \ge 0$.

---

## ADR-MOD-002: Vehicle Exposure Offsets ($\log(\text{Registered Passenger Cars})$)
* **Status:** Accepted
* **Context:** Urban counties (e.g. Stockholm) experience higher raw accident counts than rural counties (e.g. Gotland) purely due to traffic volume, which can confound weather severity signals.
* **Decision:** Incorporate $\log(\text{Registered Passenger Cars}_i)$ as an exposure offset in the model formulation.
* **Rationale:** The offset forces the model to learn the weather-induced rate multiplier per vehicle, preventing population scale from masking meteorological risks.

---

## ADR-MOD-003: Empirical Percentile Risk Tiers Calibrated per County Centroid
* **Status:** Accepted
* **Context:** A national absolute threshold (e.g., "10 accidents = Red Alert") fails because 10 accidents is routine in Stockholm but a major crisis in Jämtland.
* **Decision:** Map continuous predictions $\hat{y}_{i,t}$ to risk tiers using each county's empirical percentiles ($P_{50}, P_{75}, P_{90}$).
* **Rationale:** Alerts reflect localized capacity stress and statistical anomalies relative to that specific county's infrastructure and emergency response capabilities.

---

## ADR-MOD-004: TimeSeriesSplit with 24-Hour Embargo Buffer
* **Status:** Accepted
* **Context:** Random $K$-fold cross-validation leaks autocorrelation and multi-day storm patterns between training and validation folds.
* **Decision:** Enforce forward-chaining `TimeSeriesSplit` with a 24-hour embargo gap between train and test slices.
* **Rationale:** Completely eliminates future-lookahead leakage and reflects true real-world deployment conditions.

---

## ADR-MOD-005: Automated Tree SHAP 65% Attribution Ceiling Gate
* **Status:** Accepted
* **Context:** Complex gradient boosted trees can silently overfit or latch onto spurious metadata shortcuts (e.g. calendar artifacts).
* **Decision:** Run an automated post-training SHAP audit ([`models/leakage_sentinel.py`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/models/leakage_sentinel.py)) that halts deployment if any single feature accounts for $>65\%$ of attribution.
* **Rationale:** Ensures balanced multivariable learning and provides transparency for public safety stakeholders.
