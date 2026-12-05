import numpy as np
import pandas as pd
from typing import Dict, Any, Tuple, Optional
from sklearn.metrics import f1_score, recall_score, mean_squared_error, mean_absolute_error


def poisson_deviance(y_true: np.ndarray, y_pred: np.ndarray, eps: float = 1e-9) -> float:
    """
    Computes mean Poisson deviance:
    2 * sum(y * log(y / y_hat) - (y - y_hat)) / N
    """
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    y_pred = np.clip(y_pred, eps, None)

    dev = np.zeros_like(y_true, dtype=float)
    pos_mask = y_true > 0
    dev[pos_mask] = y_true[pos_mask] * np.log(y_true[pos_mask] / y_pred[pos_mask])
    dev -= (y_true - y_pred)
    return float(2.0 * np.mean(dev))


def compute_numerical_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, float]:
    """Computes deviance, RMSE, and MAE."""
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)

    rmse = float(np.sqrt(mean_squared_error(y_true, y_pred)))
    mae = float(mean_absolute_error(y_true, y_pred))
    p_dev = poisson_deviance(y_true, y_pred)

    return {
        "poisson_deviance": round(p_dev, 4),
        "rmse": round(rmse, 4),
        "mae": round(mae, 4),
    }


def compute_county_empirical_thresholds(
    y_history: pd.Series,
    county_codes: pd.Series,
) -> Dict[str, Tuple[float, float, float]]:
    """
    Computes empirical (P50, P75, P90) incident thresholds per county code.
    Returns: {county_code: (p50, p75, p90)}
    """
    df = pd.DataFrame({"county": county_codes, "y": y_history})
    thresholds = {}
    for county, group in df.groupby("county"):
        vals = group["y"].values
        p50 = float(np.percentile(vals, 50))
        p75 = float(np.percentile(vals, 75))
        p90 = float(np.percentile(vals, 90))
        thresholds[str(county)] = (p50, p75, p90)
    return thresholds


def map_to_risk_tiers(
    y_values: np.ndarray,
    county_codes: pd.Series,
    thresholds: Optional[Dict[str, Tuple[float, float, float]]] = None,
) -> np.ndarray:
    """
    Maps continuous count predictions or observations into 4 operational risk tiers:
    0: Low Risk (<= P50)
    1: Moderate Risk (P50 < y <= P75)
    2: High Risk (P75 < y <= P90)
    3: Severe Risk (> P90)
    """
    tiers = []
    codes = [str(c) for c in county_codes]

    for val, code in zip(y_values, codes):
        if thresholds and code in thresholds:
            p50, p75, p90 = thresholds[code]
        else:
            # Fallback baseline percentiles across Sweden
            p50, p75, p90 = 1.0, 3.0, 5.0

        if val <= p50:
            tiers.append("LOW")
        elif val <= p75:
            tiers.append("MODERATE")
        elif val <= p90:
            tiers.append("HIGH")
        else:
            tiers.append("SEVERE")

    return np.array(tiers)


def compute_risk_classification_metrics(
    y_true_tiers: np.ndarray,
    y_pred_tiers: np.ndarray,
) -> Dict[str, float]:
    """Computes Macro-F1 score and Severe Risk Recall."""
    f1_macro = float(f1_score(y_true_tiers, y_pred_tiers, average="macro", zero_division=0))
    severe_recall = float(
        recall_score(
            (y_true_tiers == "SEVERE").astype(int),
            (y_pred_tiers == "SEVERE").astype(int),
            zero_division=0,
        )
    )

    return {
        "risk_tier_f1_macro": round(f1_macro, 4),
        "severe_risk_recall": round(severe_recall, 4),
    }
