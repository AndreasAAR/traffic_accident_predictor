# Predictive Modeling Subsystem Architecture (`models/`)

## 1. Machine Learning Pipeline Architecture

The modeling pipeline consumes feature marts from DuckDB, trains Poisson models with exposure offsets, audits feature attributions, and produces 10-day forward risk projections:

```
        ┌────────────────────────────────────────────────────────┐
        │  Feature Marts (mart_county_risk_daily, DuckDB)        │
        └───────────────────────────┬────────────────────────────┘
                                    │
                                    ▼
        ┌────────────────────────────────────────────────────────┐
        │ 1. Feature Store Assembly (`feature_store.py`)         │
        │    - Weather signals (halka, road ice index, gusts)    │
        │    - Exposure offset: log(Registered Passenger Cars)   │
        └───────────────────────────┬────────────────────────────┘
                                    │
                                    ▼
        ┌────────────────────────────────────────────────────────┐
        │ 2. Poisson Training Pipeline (`train_predictor.py`)    │
        │    - Primary: LightGBM Poisson Regressor               │
        │    - Baseline: Poisson GLM (interpretability ratios)   │
        │    - Validation: TimeSeriesSplit (24h embargo gap)     │
        └───────────────────────────┬────────────────────────────┘
                                    │
                     ┌──────────────┴──────────────┐
                     ▼                             ▼
        ┌─────────────────────────┐   ┌─────────────────────────┐
        │ 3. Leakage Sentinel     │   │ 4. Evaluation Suite     │
        │    (`leakage_sentinel`) │   │    (`evaluate.py`)      │
        │    SHAP share <= 65%    │   │    Poisson deviance     │
        │    Permutation audit    │   │    Severe spike recall  │
        └────────────┬────────────┘   └────────────┬────────────┘
                     │                             │
                     └──────────────┬──────────────┘
                                    ▼
        ┌────────────────────────────────────────────────────────┐
        │ 5. Inference & Risk Scoring Engine (`inference.py`)    │
        │    - Consumes 10-day forward NWP forecasts (snow1g)    │
        │    - Maps ŷ to County Percentile Tiers (P50, P75, P90) │
        │    - Feeds Streamlit UI & Folium Static Map            │
        └────────────────────────────────────────────────────────┘
```

---

## 2. Mathematical Formulation

### 2.1 Poisson Objective with Exposure Offset
Accident counts $y_{i,t} \in \{0, 1, 2, \dots\}$ are modeled with a log-linear link function:

$$\log(\mathbb{E}[y_{i,t}]) = \mathbf{x}_{i,t}^T \boldsymbol{\beta} + \log(\text{Registered Passenger Cars}_i)$$

$$\mathbb{E}[y_{i,t}] = \exp\left(\mathbf{x}_{i,t}^T \boldsymbol{\beta}\right) \times \text{Registered Passenger Cars}_i$$

* **Deviance Loss Function:**
  $$\mathcal{L}(y, \hat{y}) = 2 \sum_{i,t} \left( y_{i,t} \log \frac{y_{i,t}}{\hat{y}_{i,t}} - (y_{i,t} - \hat{y}_{i,t}) \right)$$

### 2.2 Operational Percentile Tiering
Continuous predictions $\hat{y}_{i,t}$ map to 4 localized operational risk tiers:
* 🟢 **Low Risk:** $\hat{y}_{i,t} \le P_{50}(y_i)$ (Baseline traffic)
* 🟡 **Moderate Risk:** $P_{50}(y_i) < \hat{y}_{i,t} \le P_{75}(y_i)$ (Elevated road hazard)
* 🟠 **High Risk:** $P_{75}(y_i) < \hat{y}_{i,t} \le P_{90}(y_i)$ (Severe weather alert)
* 🔴 **Severe Risk:** $\hat{y}_{i,t} > P_{90}(y_i)$ (Emergency capacity stress)

---

## 3. Anti-Leakage Defense Architecture
1. **TimeSeriesSplit:** Temporal cross-validation with an enforced 24-hour embargo buffer. Random $K$-fold splits are prohibited.
2. **SHAP Attribution Gate:** Aborts deployment if any single feature accounts for $>65\%$ total attribution.
3. **Exogenous Forecasts:** Multi-day predictions ($T+48\text{h}$, $T+72\text{h}$) strictly forbid referencing unobserved intermediate incident counts.
