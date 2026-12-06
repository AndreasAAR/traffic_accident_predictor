# Model Specifications: Swedish Traffic Incident & Risk Forecaster

## 1. Executive Summary & Objective

This document defines the mathematical formulation, feature store architecture, model selection, evaluation criteria, and MLOps continuous improvement lifecycle for predicting traffic incidents across Sweden.

The system predicts **all-cause regional traffic incident risk** across Sweden's 21 counties by combining four additive risk pillars (see **ADR-013**): (1) Regional exposure & multi-class vehicle fleet mix (Trafikanalys & SCB), (2) Swedish mobility & calendar dynamics (*röda dagar*, school breaks, *löningshelg*), (3) County-latitude astronomical daylight & twilight duration, and (4) SMHI `snow1g` meteorological hazards as a conditional multiplier — anchored to Polisen real-time incident dispatches with full-article vehicle-type & severity NLP labels (`91.2%` overall / `94.5%` non-wildlife coverage), plus NVR wildlife collisions and STRADA macro history.

---

## 2. Spatial Granularity & Hardware Performance Boundary

### 2.1 The 21 County Centroid Architecture
To guarantee real-time execution and prevent memory bottlenecks on standard commercial laptops, the spatial domain is bounded to **Sweden's 21 Counties (*län*)**, represented by their **Regional Capitals / Administrative Centroids**.

| County (*Län*) | Regional Capital | Lat | Lon | SCB Code | Police Region |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **Stockholm** | Stockholm | 59.3293 | 18.0686 | 01 | Stockholm |
| **Uppsala** | Uppsala | 59.8586 | 17.6389 | 03 | Mitt |
| **Södermanland** | Nyköping | 58.7530 | 17.0093 | 04 | Öst |
| **Östergötland** | Linköping | 58.4108 | 15.6214 | 05 | Öst |
| **Jönköping** | Jönköping | 57.7815 | 14.1562 | 06 | Öst |
| **Kronoberg** | Växjö | 56.8777 | 14.8091 | 07 | Syd |
| **Kalmar** | Kalmar | 56.6616 | 16.3616 | 08 | Syd |
| **Gotland** | Visby | 57.6348 | 18.2948 | 09 | Stockholm |
| **Blekinge** | Karlskrona | 56.1612 | 15.5869 | 10 | Syd |
| **Skåne** | Malmö | 55.6049 | 13.0038 | 12 | Syd |
| **Halland** | Halmstad | 56.6745 | 12.8578 | 13 | Väst |
| **Västra Götaland** | Göteborg | 57.7089 | 11.9746 | 14 | Väst |
| **Värmland** | Karlstad | 59.4022 | 13.5115 | 17 | Bergslagen |
| **Örebro** | Örebro | 59.2741 | 15.2066 | 18 | Bergslagen |
| **Västmanland** | Västerås | 59.6111 | 16.5464 | 19 | Mitt |
| **Dalarna** | Falun | 60.6044 | 15.6253 | 20 | Bergslagen |
| **Gävleborg** | Gävle | 60.6745 | 17.1417 | 21 | Mitt |
| **Västernorrland** | Härnösand | 62.6323 | 17.9379 | 22 | Nord |
| **Jämtland** | Östersund | 63.1767 | 14.6361 | 23 | Nord |
| **Västerbotten** | Umeå | 63.8258 | 20.2630 | 24 | Nord |
| **Norrbotten** | Luleå | 65.5848 | 22.1567 | 25 | Nord |

### 2.2 Performance Metrics on Local Hardware
* **Spatial Points:** 21 coordinates (vs. 290 municipalities).
* **Batch Forecast Ingestion:** 21 API calls × 10 forecast days = **210 rows per daily batch**.
* **Model Training Matrix:** 21 counties × 365 days = **7,665 rows/year**.
* **Training Time:** **< 10 min** on laptop CPU.
* **Inference Latency:** **< 50 milliseconds**.
* **Interactive Map Rendering:** Instantaneous Leaflet/Folium GeoJSON render with zero memory stutter.

---

## 3. The Dual-Horizon Modeling Framework

The system deploys two distinct predictive horizons tailored to operational vs. strategic planning:

```
┌──────────────────────────────────────────────────────────────────────────────┐
│                        DUAL-HORIZON MODEL ARCHITECTURE                       │
├──────────────────────────────────────┬───────────────────────────────────────┤
│ HORIZON A: Tactical 24h-72h Forecaster│ HORIZON B: Macro Monthly Forecaster   │
├──────────────────────────────────────┼───────────────────────────────────────┤
│ • Granularity: County / Day          │ • Granularity: County / Month         │
│ • Ground Truth: Polisen Feed         │ • Ground Truth: Trafikanalys & NVR    │
│ • Horizon: Next 1–3 Days             │ • Horizon: Next 1–12 Months           │
│ • Operational Focus: Halka & Blizzards│ • Strategic Focus: Seasonal Baseline  │
│ • MLOps: Daily Retraining / Drift    │ • MLOps: Monthly Audit                │
└──────────────────────────────────────┴───────────────────────────────────────┘
```

### 3.1 Horizon A: Tactical 10-Day All-Cause Incident Forecaster (Operational)
* **Objective:** Predict expected acute traffic accidents and county-normalized relative risk tiers per county up to 10 days ahead, decomposing expected risk into **Calendar/Daylight vs. Weather** contributions.
* **Target Variable ($y_{i,t}$):** Count of Swedish Police incident dispatches with `type in ('Trafikolycka', 'Trafikhinder')` for county $i$ on day $t$.
* **Planned Multi-Segment Targets (60–90+ Day Gate, ADR-013):** Leveraging Polisen full-article `vehicle_types` extraction (`91.2%` coverage), extend from **All Incidents** & **Passenger Cars** to dedicated Poisson sub-models for **Heavy Freight (`heavy_truck`/`bus`)** and **Vulnerable Road Users (`bicycle_scooter`/`pedestrian`/`motorcycle_moped`)**.
* **Primary Inputs:** 4 feature pillars — multi-class Trafikanalys fleet exposure offsets, Swedish mobility calendar, county-latitude astronomical daylight/twilight, and SMHI 10-day Point Forecasts (`snow1g` endpoint).
* **Serving:** Real-time Sweden risk map with forward-looking timeline slider, driver decomposition, and observed vehicle-type/severity analytics.

### 3.2 Horizon B: Macro Monthly Incident & Wildlife Forecaster (Strategic)
* **Objective:** Predict monthly county accident totals (Trafikanalys/STRADA) and wildlife collision volume (NVR Viltolyckor).
* **Target Variables:**
  * $y^{\text{trafa}}_{i,m}$: Total severe/fatal road collisions per county $i$ in month $m$.
  * $y^{\text{vilt}}_{i,m}$: Total reported wildlife strikes per county $i$ in month $m$ (split by Älg, Rådjur, Vildsvin).
* **Primary Inputs:** Monthly historical climate statistics (snow days, temperature anomalies, daylight hours), seasonal rutting cycles, and registered vehicle counts.

---

## 4. Feature Store Schema & Engineering

### 4.1 Meteorological Risk Signals (SMHI)
Raw forecast parameters from the `snow1g` endpoint are transformed into non-linear domain features:

| Feature Name | Type | Formula / Logic | Domain Rationale |
| :--- | :---: | :--- | :--- |
| `is_freezing_transition` (Halka) | Binary | $T_{t} < 0^\circ\text{C} \land T_{t-1} \ge 0^\circ\text{C}$ | Sudden black ice formation during freeze-thaw transitions. |
| `road_ice_risk_index` | Float [0, 1] | $f(T_{\text{air}}, \text{dew\_point}, \text{humidity}, \text{pmean})$ | High humidity + near-freezing surface temperature = frost/glaze. |
| `snow_intensity_mm_h` | Float | $\mathbb{I}(\text{pcat} \in \{1, 2\}) \times \text{pmean}$ | Direct snowfall accumulation rate affecting tire traction. |
| `freezing_rain_alert` | Binary | $\mathbb{I}(\text{pcat} \in \{5, 6\})$ | Freezing rain/drizzle creates extreme glaze hazards. |
| `wind_gust_hazard` | Binary | $\mathbb{I}(\text{gust} \ge 15.0 \text{ m/s} \land \text{pmean} > 0.5)$ | Cross-wind lane drift and vehicle rollover risk. |
| `visibility_proxy` | Float | $f(\text{tcc\_mean}, \text{pmean}, \text{pcat})$ | Heavy precipitation and cloud cover reducing driver reaction time. |

### 4.2 Exposure & Normalization Denominators
Accident raw counts scale with population. Raw counts must be normalized to prevent population size from masking weather volatility:

$$\text{Vehicle Exposure Offset}_{i} = \log\left(\text{Registered Passenger Cars}_{i}\right)$$

$$\text{Population Exposure Offset}_{i} = \log\left(\text{SCB Population}_{i}\right)$$

By including $\log(\text{Exposure})$ as an **offset** in Poisson models, the model estimates the **relative incident rate multiplier** caused by weather.

### 4.3 Temporal & Wildlife Interaction Signals
* **Day of Week:** Indicator for Friday afternoon peak and weekend travel patterns.
* **Seasonality:** $\sin(2\pi \cdot \text{day}/365)$ and $\cos(2\pi \cdot \text{day}/365)$.
* **Twilight / Rutting Flag:** $\mathbb{I}(\text{Month} \in \{10, 11\}) \times \text{Twilight Hours}$ (key predictor for NVR wildlife strikes).

---

## 5. Statistical Modeling & Formulation

### 5.1 Why Ordinary Least Squares (OLS) is Inapplicable
Accident counts $y \in \{0, 1, 2, 3, \dots\}$ are non-negative, discrete, and right-skewed. Smaller counties (e.g., Gotland, Blekinge) have many zero-incident days. Linear regression violates normality assumptions and produces negative incident counts.

### 5.2 Model Selection

#### Model 1: LightGBM Poisson Regressor (Production Primary)
* **Objective Function:** Poisson Loss / Deviance:
  $$\mathcal{L}(y, \hat{y}) = 2 \sum_{i} \left( y_i \log \frac{y_i}{\hat{y}_i} - (y_i - \hat{y}_i) \right)$$
* **Hyperparameters:** `objective="poisson"`, `learning_rate=0.03`, `max_depth=4`, `num_leaves=15`, `min_child_samples=20`.
* **Advantage:** Captures complex non-linear threshold effects (e.g. freezing precipitation having a step-function risk increase).

#### Model 2: Poisson Generalized Linear Model (Interpretability Baseline)
* **Link Function:** Log-linear:
  $$\log(\mathbb{E}[y_{i,t}]) = \beta_0 + \mathbf{x}_{i,t}^T \boldsymbol{\beta} + \log(\text{Vehicles}_i)$$
* **Advantage:** Exponentiated coefficients $\exp(\beta_k)$ provide direct multiplicative rate ratios for stakeholders (e.g., *"Freezing rain multiplies baseline incident risk by $2.35\times$"*).

#### Model 3: Random Forest Regressor (Ensemble Benchmark)
* **Configuration:** `RandomForestRegressor(n_estimators=100, criterion="poisson", max_depth=6, random_state=42)`.
* **Role:** Serves as a bagging comparative benchmark to evaluate variance reduction against LightGBM boosting.

### 5.3 Categorical Risk Tier Mapping
For operational map visualization, continuous predictions $\hat{y}_{i,t}$ are categorized into four standard risk tiers based on historical regional percentiles:

* 🟢 **Low Risk:** $\hat{y}_{i,t} \le P_{50}(y_i)$ (Normal driving conditions)
* 🟡 **Moderate Risk:** $P_{50} < \hat{y}_{i,t} \le P_{75}$ (Elevated risk, cautionary driving)
* 🟠 **High Risk:** $P_{75} < \hat{y}_{i,t} \le P_{90}$ (Severe weather, heightened patrol alert)
* 🔴 **Severe Risk:** $\hat{y}_{i,t} > P_{90}$ (Extreme weather alert, high accident probability)

### 5.4
* For recrutier interest and main selling point, give some historical accuracy latest read compared to its results for each area. e.g. for Stockholm, for the last month, we predicted X accidents and there was Y accidents. For Uppsala, we predicted X and there was Y, etc, same for short time reads and predictions.
* This is good to create interests for recruiters etc.

### 5.5 Traceability & Anti-Leakage Architecture
To ensure operational trust and prevent data leakage:
1. **Tree SHAP Explainability:** Built-in `shap.TreeExplainer` decomposes every county risk score into additive feature attributions ($\phi_m$). If any feature exceeds $>65\%$ total attribution, an automated data leakage gate halts deployment.
2. **Permutation Importance Auditing:** Validates that permuting weather columns degrades loss, confirming causal learning rather than spurious metadata memorization.
3. **Walk-Forward TimeSeriesSplit:** Forward cross-validation strictly enforces $\max(\text{train}) < \min(\text{val})$ with an embargo buffer, eliminating future-lookahead bias.
4. **Exogenous Multi-Day Inputs:** Multi-day forecasts ($T_0 + 48\text{h}$, $T_0 + 72\text{h}$) strictly forbid referencing unobserved intermediate incident counts.
---

## 6. Evaluation Framework & MLOps Feedback Loop

### 6.1 Evaluation Metrics
1. **Poisson Deviance:** Primary loss metric for count dispersion.
2. **Root Mean Squared Error (RMSE) & Mean Absolute Error (MAE):** For numerical count validation.
3. **Macro-Averaged F1 Score:** For the 4-tier risk classification.
4. **Severe Risk Recall:** Percentage of actual severe incident spikes successfully flagged $\ge 24\text{h}$ in advance.

### 6.2 The Self-Improving MLOps Lifecycle

```mermaid
sequenceDiagram
    autonumber
    actor Scheduler as Task Scheduler (Daily 06:00)
    participant SMHI as SMHI snow1g API
    participant Inf as Inference Engine
    participant Map as Sweden Risk Map UI
    participant Polisen as Polisen API
    participant Eval as MLOps Evaluator
    participant DB as SQLite / MLflow

    Scheduler->>SMHI: Fetch 10-day forecast for 21 county capitals
    SMHI-->>Inf: Return hourly meteorological forecasts
    Inf->>Inf: Compute Halka & weather risk features
    Inf->>Map: Update 24h-72h predicted risk tiers on Map
    
    Note over Scheduler, Polisen: Next Day (T+1 at 06:00)
    Scheduler->>Polisen: Ingest actual police accident records for Day T
    Polisen-->>Eval: Return ground truth incident count
    Eval->>Eval: Calculate Poisson Deviance & Tier Recall
    Eval->>DB: Log run metrics & model performance
    
    alt Error Spikes or Drift Detected
        Eval->>Inf: Trigger automated model re-fit with sliding window
    end
```

---

## 7. Deliverables & Portfolio Integration

1. **`specs/model_specs.md`**: Living mathematical and engineering architecture specification (this file).
2. **`ingestion/trafikanalys_fetcher.py`**: Fetch vehicle registration exposure metrics from Trafa/SCB.
3. **`models/feature_store.py`**: Spatio-temporal join script assembling the 21-county training matrix.
4. **`models/train_predictor.py`**: LightGBM Poisson model training with MLflow/SQLite logging.
5. **`visualization/app.py`**: Interactive Streamlit dashboard with Folium/PyDeck Sweden choropleths and forward-looking sliders.
6. **`visualization/export_static_map.py`**: Zero-dependency standalone HTML/Leaflet map export for direct GitHub Pages showcase.
