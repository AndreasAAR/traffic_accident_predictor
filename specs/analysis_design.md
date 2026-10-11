# Analysis & Modeling Design: Traceable, Leakage-Free Incident Forecasting

## 1. Executive Summary & Design Principles

The primary objective of the prediction system is to forecast regional traffic incidents across Sweden with high operational accuracy, low computational overhead (< 2 seconds per training cycle on standard laptops), and strict mathematical integrity.

Three non-negotiable principles govern the analysis design:
1. **Computational Efficiency:** Real-time runnability on standard hardware using Sweden's 21 County Centroid architecture.
2. **End-to-End Traceability:** 100% explainability for every prediction using SHAP (SHapley Additive exPlanations) and rate multipliers, ensuring stakeholders (emergency services, insurance) understand *why* an alert was issued.
3. **Zero Data Leakage:** Mathematical protocols eliminating future-lookahead bias, autoregressive target contamination, and train/test mismatch.

---

## 2. Model Selection: Random Forest vs. LightGBM vs. Poisson GLM

Because traffic incidents are non-negative, discrete counts ($0, 1, 2, \dots$) that exhibit positive skew and zero-inflation, models must be configured for Poisson or Tweedie distributions rather than Gaussian Mean Squared Error (MSE).

### 2.1 Architectural Comparison

| Dimension | Random Forest (`sklearn`) | LightGBM (`objective='poisson'`) | Poisson GLM (`statsmodels`) |
| :--- | :--- | :--- | :--- |
| **Primary Advantage** | Familiar ensemble bagging; robust to severe outliers | **Ultra-fast gradient boosting; native Poisson loss; tiny footprint** | **Pure glass-box interpretability; un-cheatable linear baseline** |
| **Training Speed (21 Counties)** | ~1.5–3.0 seconds | **< 0.10 seconds** | **< 0.05 seconds** |
| **Model Size / Serialization** | Large (5–25 MB) | **Tiny (< 100 KB)** | Negligible (< 10 KB) |
| **Traceability Engine** | Gini Impurity, Permutation, Tree SHAP | **Tree SHAP (`TreeExplainer`), Gain, Permutation** | Exponentiated coefficients ($\exp(\beta_j)$) |
| **Non-Linear Interactions** | Moderate (depth-limited) | **Superior** (captures sharp $0^\circ\text{C}$ *halka* step functions) | Poor (requires manual interaction terms) |
| **Extrapolation** | Cannot extrapolate beyond training bounds | Bounded by leaf priors | Log-linear extrapolation |

### 2.2 The Recommended Dual-Engine Architecture
Rather than relying on a single opaque black box, the system deploys:
1. **Production Engine — LightGBM Poisson Regressor:**
   * High capacity to capture meteorological non-linearities (e.g. frost transitions, snowfall thresholds, wind gust interactions).
   * Blazing execution speed enabling instant on-laptop training and automated daily refitting.
2. **Reference Benchmark — Poisson Generalized Linear Model (GLM):**
   * Acts as a strict sanity check. If LightGBM's predictions diverge radically from the GLM, an automated audit triggers to inspect feature interactions.
3. **Random Forest Support:**
   * Available as an optional ensemble component (`RandomForestRegressor(criterion='poisson', n_estimators=100)`) for comparative benchmarking.

---

## 3. Data Leakage Defense Protocols

Data leakage occurs when training data inadvertently includes signals that would not be available at inference time, leading to artificially inflated evaluation scores that collapse in production.

```
┌────────────────────────────────────────────────────────────────────────┐
│                        DATA LEAKAGE ATTACK VECTORS                     │
├──────────────────────────┬─────────────────────────────────────────────┤
│ Leakage Vector           │ Defense Mechanism                           │
├──────────────────────────┼─────────────────────────────────────────────┤
│ 1. Temporal Lookahead    │ Walk-Forward TimeSeriesSplit with Embargo   │
│ 2. Autoregressive Target │ Strict T_0 Cutoff & Exogenous Multi-Day     │
│ 3. Forecast vs. Obs      │ Train on Forecast Archive or Perturbed Obs  │
│ 4. Target Encoding       │ Exogenous Exposure Offsets (SCB/Trafa)      │
└──────────────────────────┴─────────────────────────────────────────────┘
```

### 3.1 Protocol 1: Walk-Forward Temporal Cross-Validation
* **Vulnerability:** Standard random $K$-fold cross-validation mixes future events into past training partitions. A model predicting an accident on October 10 using October 11 data has cheated.
* **Defense:** Implement `TimeSeriesSplit` with a 24-hour embargo buffer:
  $$\mathcal{D}_{\text{train}}^{(k)} = \{t \le T_k\} \quad \longrightarrow \quad \mathcal{D}_{\text{val}}^{(k)} = \{T_k + \Delta_{\text{embargo}} < t \le T_k + \Delta_{\text{window}}\}$$
  No data from period $t > T$ is ever accessible during the training of horizon $T$.

### 3.2 Protocol 2: Autoregressive Horizon Separation
* **Vulnerability:** If predicting 72 hours ahead (Days +1, +2, +3), using `accidents_prior_24h` causes fatal leakage for Days +2 and +3 because Day +1's actual accidents have not yet occurred when the forecast is issued.
* **Defense:** 
  * In the **Direct Multi-Horizon Mode**, forward forecasts for $H \in \{24\text{h}, 48\text{h}, 72\text{h}\}$ rely **strictly on exogenous features**: SMHI weather forecasts, calendar features, day of week, and county vehicle density.
  * Autoregressive lag features are strictly indexed to the origin timestamp $T_0$.

### 3.3 Protocol 3: Operational Weather Alignment
* **Vulnerability:** Training on pristine physical station observations (`SMHI MetObs`) while inferring on forward-looking weather forecasts (`SMHI MetFcst / snow1g`). Physical sensors record exact ground truth; forecasts carry intrinsic forecast variance.
* **Defense:** Features in the training set are sourced from historical forecast snapshots or subjected to observational noise perturbation matching SMHI's historical forecast uncertainty.

### 3.4 Protocol 4: Exogenous Exposure Normalization (No Target Encoding)
* **Vulnerability:** Replacing county identifiers with target-derived statistics (e.g. mean county incident rate) over the full dataset leaks the global mean into validation sets.
* **Defense:** County scale is normalized purely via **exogenous official statistics**:
  $$\text{Offset}_i = \log(\text{Registered Passenger Cars}_i)$$
  $$\text{Incident Rate}_{i,t} = \frac{\mathbb{E}[Y_{i,t}]}{\text{Registered Passenger Cars}_i}$$
  No target variables are used to calculate static county weights.

---

## 4. Traceability & Model Explainability Framework

To maintain full transparency and verify that no feature is illicitly dominating predictions, three explainability tools are wired directly into training and inference:

### 4.1 Tree SHAP (`shap.TreeExplainer`)
Tree SHAP computes exact Shapley values in polynomial time ($\mathcal{O}(TLD^2)$), enabling instant breakdown of any predicted incident count:

$$\hat{y}_{i,t} = \phi_0 + \sum_{m=1}^{M} \phi_m(\mathbf{x}_{i,t})$$

Where:
* $\phi_0$ is the base expected incident rate across Sweden.
* $\phi_m$ is the exact positive or negative contribution of feature $m$.

#### Automated Leakage Detection Trigger:
* If any single feature accounts for **$> 65\%$** of total SHAP attribution across the test set, the training pipeline raises a `DataLeakageWarning`.
* If a model achieves $R^2 > 0.92$ or Poisson deviance drops to near zero on out-of-time data, automated alerts flag potential target leakage.

### 4.2 Permutation Feature Importance
After fitting, each feature column in the out-of-time validation set is randomly shuffled independently:
$$\Delta \mathcal{L}_m = \mathcal{L}(y, f(\mathbf{X}_{\text{shuffled}}^{(m)})) - \mathcal{L}(y, f(\mathbf{X}))$$
* **Valid Features (e.g. `is_freezing_transition`, `snow_intensity_mm_h`):** Cause significant loss degradation when permuted.
* **Spurious / Leaking Columns:** If permuting an identifier or metadata column changes loss, that column is immediately flagged and excised.

### 4.3 Stakeholder Waterfall Explanations
For every county marked **High** or **Severe** risk on the interactive Sweden map, the system outputs a human-readable explanation:
> **Jämtland (Östersund) — Severe Risk Alert (Predicted Incidents: 4.2 vs. Baseline 0.8)**
> * `+ 1.9 incidents`: Sudden freezing transition (road temperature dropped from $+2.1^\circ\text{C}$ to $-1.8^\circ\text{C}$).
> * `+ 1.1 incidents`: Heavy snowfall rate ($4.5 \text{ mm/h}$).
> * `+ 0.5 incidents`: High wind gusts ($18.2 \text{ m/s}$).
> * `- 0.1 incidents`: Off-peak Sunday traffic volume.

---

## 5. Verification & Testing Checklist

- [ ] **Temporal Split Integrity:** Unit tests assert $\max(\text{train\_timestamps}) < \min(\text{val\_timestamps})$.
- [ ] **Feature Leakage Threshold:** Test suite asserts $\max(\text{SHAP\_importance}) < 0.65$.
- [ ] **Multi-Day Lag Test:** Assert that forward forecast features at $T_0 + 48\text{h}$ do not reference targets at $T_0 + 24\text{h}$.
- [ ] **GLM Parity Test:** Assert LightGBM Poisson sign direction matches Poisson GLM coefficient signs for primary weather hazards.
