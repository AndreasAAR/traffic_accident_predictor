# Predictive Modeling & Machine Learning (`models/`)

## 1. Overview & Purpose
This module contains feature engineering pipelines, model training routines, inference scoring, and explainability sentinels for the **Swedish Regional Traffic Incident Predictor**.

Models predict **all-cause regional traffic incident counts and county-normalized risk tiers** across Sweden's 21 counties using Poisson loss formulations (`ADR-013`). Risk is structured around four additive log-rate pillars: (1) Multi-class Trafikanalys fleet exposure offsets, (2) Swedish mobility & calendar dynamics, (3) County-latitude astronomical daylight/twilight, and (4) SMHI meteorological hazards as a conditional multiplier. Full Polisen article `vehicle_types` extraction (`91.2%` coverage) enables observed vehicle-segment & severity analytics now and dedicated multi-segment sub-models (Passenger Cars, Heavy Freight, Vulnerable Road Users) once ~60–90+ days of history accumulate.

## Module Documentation Hub
* [`models/mission.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/models/mission.md) — Scope, modeling mission, and performance objectives.
* [`models/ARCHITECTURE.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/models/ARCHITECTURE.md) — End-to-end ML pipeline, Poisson loss formulation, and anti-leakage sentinels.
* [`models/CODEMAP.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/models/CODEMAP.md) — Catalog of Python scripts, functions, hyperparameters, and CLI commands.
* [`models/DECISIONS.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/models/DECISIONS.md) — Architectural decisions (Poisson vs OLS, exposure offsets, percentile tiers).
* [`models/roadmap.md`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/models/roadmap.md) — Completed milestones and upcoming modeling tasks.

---

## 2. Key Components & Scripts

| Script / Component | Role & Functionality |
| :--- | :--- |
| `feature_store.py` | Assembles the 21-county training matrix, joining weather signals (*halka*, snow rates) with vehicle exposure offsets. |
| `train_predictor.py` | Fits **LightGBM Poisson Regressor** and **Poisson GLM** with `predict_with_offset()` (`exp(raw_score + init_score)`), track-record metrics, and artifact bundling. |
| `evaluate.py` | Computes Poisson deviance, RMSE, MAE, risk tier Macro-F1, and severe incident recall on out-of-time test partitions. |
| `leakage_sentinel.py` | Automated SHAP attribution audit; fails deployment if any feature claims $> 65\%$ attribution or if lookahead leakage is detected. |
| `inference.py` | Consumes incoming 10-day SMHI forecasts (`snow1g`), scores a calm-weather counterfactual (`build_calm_weather_features`), and exports pure weather-effect percentages. |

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
**OBS!** 
Obs, build on the params to figure out optimal ones for accuracy. Pipeline framework or similar can be used to test neatly.

* **Target Variable:** Acute police incident dispatches (`Trafikolycka`, `Trafikhinder`) per county per day.
* **Exposure Offset:** $\log(\text{Registered Passenger Cars})$ included as an offset term.
* **Validation Strategy:** `TimeSeriesSplit` with a 24h embargo gap. Never use random $K$-fold splits.

---

## 4. Spatial Granularity & KPI Architecture

### 4.1 Rationale for the 21 County Centroid Architecture
All spatial aggregation, meteorological station mapping, and incident predictions are anchored to **Sweden's 21 County Centroids** (regional administrative capitals defined in [`dbt_project/seeds/county_centroids.csv`](file:///c:/Projects/Personal/weather_traffic_incident_prediction_sweden/dbt_project/seeds/county_centroids.csv)):

1. **Mitigating Extreme Zero-Inflation:**
   - At the municipality level (290 *kommuner*), over 98% of spatio-temporal cells (municipality-day pairs) record zero incidents. Zero-inflated counts destabilize gradient estimation and cause models to degenerate into predicting constants.
   - Aggregating to 21 counties consolidates incidents into continuous Poisson count distributions ($y_{i,t} \in \{0, 1, 2, \dots\}$), ensuring sufficient non-zero volume and variance for Poisson deviance optimization.

2. **Computational Tractability & In-Process Lakehouse:**
   - SMHI's `snow1g` point forecast API must be queried coordinate-by-coordinate. Querying 290 municipalities $\times$ 10 days $\times$ 24 hours yields 69,600 forecast data points per cycle, hitting API rate limits and memory ceilings.
   - In contrast, 21 centroids require exactly 21 API queries per batch (210 daily rows), generating an annual training matrix of only 7,665 rows. This trains in seconds and provides sub-50ms inference.

3. **Operational Alignment with Public Safety Agencies:**
   - Emergency dispatch coordinators (*Räddningstjänsten*, *Polismyndigheten* / Polisregioner, and *Ambulans*) deploy tactical resources, salt/grit trucks, and regional mutual aid at the county/regional level rather than per municipal street corner.

4. **Climatological & Exposure Anchor:**
   - Regional capitals concentrate the primary commuter corridors (e.g. E4, E6, E18, E20) and major SMHI synoptic weather stations. Weather parameters at these centroids serve as representative regional proxies for where vehicle-kilometers are highest.

### 4.2 How Core KPIs Relate to the Centroids

The platform's analytical and operational KPIs interact with the 21 centroids across five dimensions:

```
                                  ┌───────────────────────────────┐
                                  │      21 County Centroids      │
                                  │ (Lat, Lon, Regional Capital)  │
                                  └───────────────┬───────────────┘
                     ┌────────────────────────────┼────────────────────────────┐
                     ▼                            ▼                            ▼
        ┌─────────────────────────┐  ┌─────────────────────────┐  ┌─────────────────────────┐
        │  Target & Exposure KPIs │  │ Localized Risk Tier KPIs│  │ Meteorological Hazard   │
        ├─────────────────────────┤  ├─────────────────────────┤  ├─────────────────────────┤
        │ • Expected Incidents ŷ  │  │ • 🟢 Low (< P50)        │  │ • Halka / Black Ice     │
        │ • Exposure Offset:      │  │ • 🟡 Moderate (P50–P75) │  │ • Road Ice Risk Index   │
        │   log(Vehicles_i)       │  │ • 🟠 High (P75–P90)     │  │ • Snow Intensity (mm/h) │
        │ • Incidents / 100k cars │  │ • 🔴 Severe (> P90)     │  │ • Freezing Rain & Gusts │
        └─────────────────────────┘  └─────────────────────────┘  └─────────────────────────┘
```

#### 1. Target & Exposure KPIs
* **Expected Daily Incident Count ($\hat{y}_{i,t}$):**
  Predicted acute incident count for county centroid $i$ on day $t$. Formulated with an exposure offset:
  $$\log(\mu_{i,t}) = \mathbf{x}_{i,t}^T \boldsymbol{\beta} + \log(\text{Registered Passenger Cars}_i)$$
  $$\hat{y}_{i,t} = \exp\left(\mathbf{x}_{i,t}^T \boldsymbol{\beta}\right) \times \text{Registered Passenger Cars}_i$$
  *Why this matters:* The offset isolates the weather-induced rate multiplier from the absolute vehicle fleet size, allowing the model to distinguish weather severity from baseline traffic volume.
* **Incidents per 100k Vehicles:**
  $$\text{Incident Rate}_{i,t} = \frac{y_{i,t}}{\text{Registered Passenger Cars}_i / 100{,}000}$$
  Enables meaningful cross-county comparisons between low-exposure counties (e.g., Gotland ~35k vehicles) and high-exposure counties (e.g., Stockholm ~950k vehicles).
* **Predicted vs. Actual Scoreboard (Stakeholder KPI):**
  Compares rolling weekly/monthly predictions against ground truth per centroid (e.g., *Stockholm: Predicted 45 vs. Actual 42*), building operational trust and providing verifiable accuracy for recruiters and stakeholders.

#### 2. Localized Operational Risk Tiers (🟢 🟡 🟠 🔴)
Absolute incident counts cannot be benchmarked with a single national threshold (10 accidents in Stockholm is routine; 10 in Jämtland is a regional crisis). Therefore, risk tiers are dynamically calibrated against **each centroid's own historical empirical percentiles**:
* 🟢 **Low Risk:** $\hat{y}_{i,t} \le P_{50}(y_i)$ (Baseline traffic, normal driving conditions)
* 🟡 **Moderate Risk:** $P_{50}(y_i) < \hat{y}_{i,t} \le P_{75}(y_i)$ (Elevated caution, wet or freezing slush)
* 🟠 **High Risk:** $P_{75}(y_i) < \hat{y}_{i,t} \le P_{90}(y_i)$ (Severe weather, heightened emergency patrol alert)
* 🔴 **Severe Risk:** $\hat{y}_{i,t} > P_{90}(y_i)$ (Extreme road hazard, capacity stress warning)

#### 3. Centroid-Anchored Meteorological Hazard Indices
Point forecasts from SMHI's `snow1g` endpoint are queried at each centroid $(lat_i, lon_i)$ to compute physics-informed hazard features:
* **Freezing Transition (`is_freezing_transition` / *Halka*):** Detects freeze-thaw crossing ($T_t < 0^\circ\text{C} \land T_{t-1} \ge 0^\circ\text{C}$) where black ice forms instantaneously on roads.
* **Road Ice Risk Index (`road_ice_risk_index`):** Evaluates humidity, air temperature, and dew point spread near $0^\circ\text{C}$ to capture frost and glaze probability.
* **Snowfall Rate (`snow_intensity_mm_h`):** Direct precipitation intensity when precipitation category `pcat` indicates snow or sleet.
* **Freezing Rain Alert (`freezing_rain_alert`):** Step-function hazard indicator for supercooled rain (`pcat in (5, 6)`).
* **Wind Gust Hazard (`wind_gust_hazard`):** Cross-wind rollover and lane drift risk ($gust \ge 15\text{ m/s} \land \text{pmean} > 0.5$).

#### 4. Model Evaluation & MLOps Audit KPIs
* **County-Level Poisson Deviance:**
  $$\mathcal{D}(y_i, \hat{y}_i) = 2 \sum_t \left( y_{i,t} \log \frac{y_{i,t}}{\hat{y}_{i,t}} - (y_{i,t} - \hat{y}_{i,t}) \right)$$
  Monitors whether model dispersion holds across both small and large counties.
* **Severe Incident Recall ($\ge 24\text{h}$ Lead Time):**
  $$\text{Severe Recall}_i = \frac{\sum_t \mathbb{I}(\hat{y}_{i,t} > P_{90} \land y_{i,t} > P_{90})}{\sum_t \mathbb{I}(y_{i,t} > P_{90})}$$
  Ensures the platform reliably flags severe spikes in advance for each county.
* **SHAP Feature Attribution Ceiling:**
  Tree SHAP decomposes predictions into feature-level contributions $\phi_m$. Sentinels verify that no single feature claims $>65\%$ total attribution, confirming balanced multivariable learning.

