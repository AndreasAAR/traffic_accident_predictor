import os
import sys
import argparse
import joblib
import numpy as np
import pandas as pd
from typing import Dict, Any, Optional
import warnings
import lightgbm as lgb
from sklearn.linear_model import PoissonRegressor

warnings.filterwarnings("ignore", message=".*eval_set.*")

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
        "min_child_samples": 5,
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

    if model_type == "lightgbm":
        model = train_lightgbm_poisson(
            X_train, y_train, exp_train, X_val, y_val, exp_val
        )
        init_score_val = exp_val.values - np.mean(exp_train.values)
        y_pred = model.predict(X_val, init_score=init_score_val)
    elif model_type == "glm":
        model = train_glm_poisson(X_train, y_train, exp_train)
        y_pred = model.predict(X_val)
    else:
        raise ValueError(f"Unknown model_type '{model_type}'. Choose 'lightgbm' or 'glm'.")

    # Enforce non-negativity
    y_pred = np.clip(y_pred, 0.0, None)

    # Evaluation
    metrics = compute_numerical_metrics(y_val.values, y_pred)
    thresholds = compute_county_empirical_thresholds(y_train, df_all.loc[train_mask, "county_code"])
    y_true_tiers = map_to_risk_tiers(y_val.values, df_all.loc[val_mask, "county_code"], thresholds)
    y_pred_tiers = map_to_risk_tiers(y_pred, df_all.loc[val_mask, "county_code"], thresholds)
    clf_metrics = compute_risk_classification_metrics(y_true_tiers, y_pred_tiers)
    metrics.update(clf_metrics)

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
        "mean_exposure_train": float(np.mean(exp_train.values)),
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
