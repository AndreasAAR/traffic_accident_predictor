import os
import sys
import argparse
import joblib
import numpy as np
import pandas as pd
from typing import Dict, Any, Optional
import lightgbm as lgb
from sklearn.linear_model import PoissonRegressor

from models.feature_store import load_training_data, FEATURE_COLUMNS, TARGET_COLUMNS
from models.evaluate import (
    compute_numerical_metrics,
    compute_county_empirical_thresholds,
    map_to_risk_tiers,
    compute_risk_classification_metrics,
)

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DEFAULT_MODEL_DIR = os.path.join(REPO_ROOT, "data", "models")


def train_lightgbm_poisson(
    X_train: pd.DataFrame,
    y_train: pd.Series,
    exposure_train: pd.Series,
    X_val: Optional[pd.DataFrame] = None,
    y_val: Optional[pd.Series] = None,
    exposure_val: Optional[pd.Series] = None,
    params: Optional[Dict[str, Any]] = None,
) -> lgb.LGBMRegressor:
    """
    Fits a LightGBM Poisson Regressor incorporating exposure offsets.
    """
    default_params = {
        "objective": "poisson",
        "learning_rate": 0.03,
        "max_depth": 4,
        "num_leaves": 15,
        "min_child_samples": 8,
        "colsample_bytree": 0.8,
        "subsample": 0.85,
        "subsample_freq": 1,
        "n_estimators": 100,
        "random_state": 42,
        "verbose": -1,
    }
    if params:
        default_params.update(params)

    model = lgb.LGBMRegressor(**default_params)
    
    # We pass normalized exposure offset via sample_weight or fit directly
    # Since y_rate = y / exposure, we can weight or fit on y with init_score
    init_score_train = exposure_train.values - np.mean(exposure_train.values)
    
    if X_val is not None and y_val is not None and exposure_val is not None:
        init_score_val = exposure_val.values - np.mean(exposure_train.values)
        model.fit(
            X_train,
            y_train,
            init_score=init_score_train,
            eval_X=X_val,
            eval_y=y_val,
            eval_init_score=[init_score_val],
        )
    else:
        model.fit(X_train, y_train, init_score=init_score_train)

    return model


def predict_with_offset(
    model: Any,
    model_type: str,
    X: pd.DataFrame,
    init_score: np.ndarray,
) -> np.ndarray:
    """
    Predicts expected Poisson counts while explicitly applying the log-exposure offset.
    LGBMRegressor.predict(X, init_score=...) silently ignores init_score in LightGBM's
    sklearn wrapper, so we reconstruct exp(raw_score + init_score) directly.
    """
    if model_type == "lightgbm":
        raw_margin = model.predict(X, raw_score=True)
        return np.clip(np.exp(raw_margin + init_score), 0.0, None)
    if model_type == "glm":
        return np.clip(model.predict(X) * np.exp(init_score), 0.0, None)
    raise ValueError(f"Unknown model_type '{model_type}'. Choose 'lightgbm' or 'glm'.")


def train_glm_poisson(
    X_train: pd.DataFrame,
    y_train: pd.Series,
    exposure_train: pd.Series,
) -> PoissonRegressor:
    """
    Fits a Poisson GLM baseline using scikit-learn.
    """
    glm = PoissonRegressor(alpha=1e-3, max_iter=300)
    # Using exposure weights
    weights = np.exp(exposure_train.values - np.mean(exposure_train.values))
    glm.fit(X_train, y_train, sample_weight=weights)
    return glm


def run_training(
    target: str = "traffic_accidents",
    model_type: str = "lightgbm",
    val_days: int = 1,
    output_dir: str = DEFAULT_MODEL_DIR,
) -> Dict[str, Any]:
    """
    Executes walk-forward training, evaluation, and model artifact serialization.
    """
    os.makedirs(output_dir, exist_ok=True)
    print(f"Loading training matrix for target '{target}'...")
    X, y, exposure, meta = load_training_data(target=target)

    # Avoid duplicate columns if meta shares columns with X
    meta_cols = [c for c in meta.columns if c not in FEATURE_COLUMNS]
    df_all = pd.concat([meta[meta_cols], X, exposure.rename("exposure"), y.rename("y")], axis=1)
    df_all = df_all.sort_values(["incident_date", "county_code"]).reset_index(drop=True)

    unique_dates = sorted(df_all["incident_date"].unique())
    print(f"Total rows: {len(df_all)} across {len(unique_dates)} dates: {unique_dates[0]} to {unique_dates[-1]}")

    if len(unique_dates) <= val_days:
        cutoff = unique_dates[0]
        train_mask = pd.Series(True, index=df_all.index)
        val_mask = train_mask
        print("Note: Small date range detected; evaluating on full set.")
    else:
        cutoff = unique_dates[-val_days]
        train_mask = df_all["incident_date"] < cutoff
        val_mask = df_all["incident_date"] >= cutoff

    X_train = df_all.loc[train_mask, FEATURE_COLUMNS]
    y_train = df_all.loc[train_mask, "y"]
    exp_train = df_all.loc[train_mask, "exposure"]

    X_val = df_all.loc[val_mask, FEATURE_COLUMNS]
    y_val = df_all.loc[val_mask, "y"]
    exp_val = df_all.loc[val_mask, "exposure"]

    print(f"Training set: {len(X_train)} samples | Validation set: {len(X_val)} samples")

    mean_exp_train = float(np.mean(exp_train.values))
    init_score_val = exp_val.values - mean_exp_train

    if model_type == "lightgbm":
        model = train_lightgbm_poisson(
            X_train, y_train, exp_train, X_val, y_val, exp_val
        )
    elif model_type == "glm":
        model = train_glm_poisson(X_train, y_train, exp_train)
    else:
        raise ValueError(f"Unknown model_type '{model_type}'. Choose 'lightgbm' or 'glm'.")

    y_pred = predict_with_offset(model, model_type, X_val, init_score_val)

    # Evaluation
    metrics = compute_numerical_metrics(y_val.values, y_pred)
    thresholds = compute_county_empirical_thresholds(y_train, df_all.loc[train_mask, "county_code"])
    y_true_tiers = map_to_risk_tiers(y_val.values, df_all.loc[val_mask, "county_code"], thresholds)
    y_pred_tiers = map_to_risk_tiers(y_pred, df_all.loc[val_mask, "county_code"], thresholds)
    clf_metrics = compute_risk_classification_metrics(y_true_tiers, y_pred_tiers)
    metrics.update(clf_metrics)

    # Historical Predicted vs. Observed Track Record across all collected dates
    init_score_all = df_all["exposure"].values - mean_exp_train
    df_history = df_all[["incident_date", "county_code", "county_name", "y"]].copy()
    df_history["y_pred"] = predict_with_offset(model, model_type, df_all[FEATURE_COLUMNS], init_score_all)

    county_typical_baselines = {
        str(int(c)): round(float(grp["y_pred"].mean()), 4)
        for c, grp in df_history.groupby("county_code")
    }

    # Top 10 global feature drivers normalized to 100%
    if model_type == "lightgbm" and hasattr(model, "booster_"):
        raw_imp = np.array(model.booster_.feature_importance(importance_type="gain"), dtype=float)
        if raw_imp.sum() <= 0:
            raw_imp = np.array(model.feature_importances_, dtype=float)
    elif hasattr(model, "coef_"):
        raw_imp = np.abs(np.array(model.coef_, dtype=float))
    else:
        raw_imp = np.zeros(len(FEATURE_COLUMNS), dtype=float)

    total_imp = float(raw_imp.sum())
    feature_importances = []
    if total_imp > 0:
        pairs = sorted(
            zip(FEATURE_COLUMNS, (raw_imp / total_imp) * 100.0),
            key=lambda x: x[1],
            reverse=True,
        )[:10]
        feature_importances = [
            {"feature": col, "importance_pct": round(float(pct), 1)}
            for col, pct in pairs
            if pct > 0
        ]

    daily_series = []
    for d, grp in df_history.groupby("incident_date", sort=True):
        pred_sum = float(grp["y_pred"].sum())
        act_sum = float(grp["y"].sum())
        band = 1.28 * float(np.sqrt(max(pred_sum, 0.01)))
        daily_series.append({
            "date": str(d)[:10],
            "predicted_total": round(pred_sum, 2),
            "actual_total": int(round(act_sum)),
            "p10_total": round(max(0.0, pred_sum - band), 2),
            "p90_total": round(pred_sum + band, 2),
            "is_holdout": bool(d >= cutoff),
        })

    county_breakdown = []
    for cname, grp in df_history.groupby("county_name"):
        p_sum = float(grp["y_pred"].sum())
        a_sum = float(grp["y"].sum())
        mae_c = float(np.mean(np.abs(grp["y"].values - grp["y_pred"].values)))
        county_breakdown.append({
            "county_name": str(cname),
            "predicted_sum": round(p_sum, 2),
            "actual_sum": int(round(a_sum)),
            "mae": round(mae_c, 3),
        })
    county_breakdown.sort(key=lambda r: (-r["actual_sum"], -r["predicted_sum"], r["county_name"]))

    validation_history = {
        "evaluated_days": int(len(unique_dates)),
        "target_benchmark_days": 30,
        "daily_series": daily_series,
        "county_breakdown": county_breakdown,
    }

    print("\n--- Model Evaluation Results ---")
    for k, v in metrics.items():
        print(f"  {k}: {v}")

    # Serialize artifacts
    artifact_path = os.path.join(output_dir, f"{model_type}_{target}.joblib")
    bundle = {
        "model": model,
        "model_type": model_type,
        "target": target,
        "feature_columns": FEATURE_COLUMNS,
        "thresholds": thresholds,
        "metrics": metrics,
        "validation_history": validation_history,
        "county_typical_baselines": county_typical_baselines,
        "feature_importances": feature_importances,
        "mean_exposure_train": mean_exp_train,
    }
    joblib.dump(bundle, artifact_path)
    print(f"\nSaved model artifact bundle to: {artifact_path}")

    return {
        "artifact_path": artifact_path,
        "metrics": metrics,
        "n_train": len(X_train),
        "n_val": len(X_val),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train Incident Prediction Model")
    parser.add_argument("--target", default="traffic_accidents", choices=list(TARGET_COLUMNS.keys()))
    parser.add_argument("--model-type", default="lightgbm", choices=["lightgbm", "glm"])
    args = parser.parse_args()

    run_training(target=args.target, model_type=args.model_type)
