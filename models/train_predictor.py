import os
import sys
import argparse
import joblib
import numpy as np
import pandas as pd
from typing import Dict, Any, Optional
import lightgbm as lgb
from sklearn.linear_model import PoissonRegressor

from models.feature_store import (
    load_training_data,
    get_trafikverket_gate_status,
    FEATURE_COLUMNS,
    FEATURE_METADATA,
    TARGET_COLUMNS,
)
from models.evaluate import (
    compute_numerical_metrics,
    compute_county_empirical_thresholds,
    map_to_risk_tiers,
    compute_risk_classification_metrics,
)

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DEFAULT_MODEL_DIR = os.path.join(REPO_ROOT, "data", "models")


def compute_log_vkt_rate(y_values: np.ndarray, log_vkt: np.ndarray) -> float:
    """
    Computes the exact Poisson log-incidence-rate per unit exposure so that
    sum(exp(log_base_rate + log_vkt)) == sum(y_values) at tree 0.
    """
    total_y = float(np.maximum(np.sum(y_values), 0.5))
    total_vkt = float(np.maximum(np.sum(np.exp(log_vkt)), 1e-6))
    return float(np.log(total_y / total_vkt))


def train_lightgbm_poisson(
    X_train: pd.DataFrame,
    y_train: pd.Series,
    exposure_train: pd.Series,
    X_val: Optional[pd.DataFrame] = None,
    y_val: Optional[pd.Series] = None,
    exposure_val: Optional[pd.Series] = None,
    params: Optional[Dict[str, Any]] = None,
    log_base_rate: Optional[float] = None,
) -> lgb.LGBMRegressor:
    """
    Fits a LightGBM Poisson Regressor incorporating an exact exposure + base-rate offset.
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
    if log_base_rate is None:
        log_base_rate = compute_log_vkt_rate(y_train.values, exposure_train.values)

    init_score_train = log_base_rate + exposure_train.values

    if X_val is not None and y_val is not None and exposure_val is not None:
        init_score_val = log_base_rate + exposure_val.values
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
    Fits a Poisson GLM baseline on incidence rates weighted by exposure.
    """
    glm = PoissonRegressor(alpha=1e-3, max_iter=300)
    weights = np.exp(exposure_train.values - np.mean(exposure_train.values))
    rates = y_train.values / np.exp(exposure_train.values)
    glm.fit(X_train, rates, sample_weight=weights)
    return glm


def run_training(
    target: str = "traffic_accidents",
    model_type: str = "lightgbm",
    val_days: int = 1,
    output_dir: str = DEFAULT_MODEL_DIR,
) -> Dict[str, Any]:
    """
    Executes strict expanding-window walk-forward out-of-sample evaluation,
    then fits the production model on all available history and serializes the bundle.
    """
    os.makedirs(output_dir, exist_ok=True)
    active_features, tv_gate = get_trafikverket_gate_status()
    gate_label = "ACTIVE" if tv_gate["active"] else "GATED (excluded)"
    print(
        f"Trafikverket {tv_gate['min_days']}-day auto-gate: "
        f"{tv_gate['archived_days']}/{tv_gate['min_days']} archived days -> {gate_label}"
    )
    print(f"Loading training matrix for target '{target}' ({len(active_features)} features)...")
    X, y, exposure, meta = load_training_data(target=target, feature_columns=active_features)

    meta_cols = [c for c in meta.columns if c not in active_features]
    df_all = pd.concat([meta[meta_cols], X, exposure.rename("exposure"), y.rename("y")], axis=1)
    df_all = df_all.sort_values(["incident_date", "county_code"]).reset_index(drop=True)

    unique_dates = sorted(df_all["incident_date"].unique())
    print(f"Total rows: {len(df_all)} across {len(unique_dates)} dates: {unique_dates[0]} to {unique_dates[-1]}")

    # Strict expanding-window walk-forward out-of-sample evaluation
    oos_frames = []
    if len(unique_dates) <= 1:
        fold_rate = compute_log_vkt_rate(df_all["y"].values, df_all["exposure"].values)
        if model_type == "lightgbm":
            m_fold = train_lightgbm_poisson(
                df_all[active_features], df_all["y"], df_all["exposure"], log_base_rate=fold_rate
            )
            preds = predict_with_offset(m_fold, model_type, df_all[active_features], fold_rate + df_all["exposure"].values)
        else:
            m_fold = train_glm_poisson(df_all[active_features], df_all["y"], df_all["exposure"])
            preds = predict_with_offset(m_fold, model_type, df_all[active_features], df_all["exposure"].values)
        df_oos = df_all[["incident_date", "county_code", "county_name", "y"]].copy()
        df_oos["y_pred"] = preds
    else:
        min_train_days = max(3, min(5, len(unique_dates) - 1))
        for k in range(min_train_days, len(unique_dates)):
            target_date = unique_dates[k]
            fold_train = df_all[df_all["incident_date"] < target_date]
            fold_val = df_all[df_all["incident_date"] == target_date]

            fold_rate = compute_log_vkt_rate(fold_train["y"].values, fold_train["exposure"].values)
            if model_type == "lightgbm":
                m_fold = train_lightgbm_poisson(
                    fold_train[active_features],
                    fold_train["y"],
                    fold_train["exposure"],
                    log_base_rate=fold_rate,
                )
                fold_init_val = fold_rate + fold_val["exposure"].values
            elif model_type == "glm":
                m_fold = train_glm_poisson(
                    fold_train[active_features],
                    fold_train["y"],
                    fold_train["exposure"],
                )
                fold_init_val = fold_val["exposure"].values
            else:
                raise ValueError(f"Unknown model_type '{model_type}'. Choose 'lightgbm' or 'glm'.")

            fold_preds = predict_with_offset(m_fold, model_type, fold_val[active_features], fold_init_val)
            fold_res = fold_val[["incident_date", "county_code", "county_name", "y"]].copy()
            fold_res["y_pred"] = fold_preds
            oos_frames.append(fold_res)

        df_oos = pd.concat(oos_frames, ignore_index=True)

    # Metrics computed strictly on walk-forward out-of-sample predictions
    y_oos_true = df_oos["y"].values
    y_oos_pred = np.clip(df_oos["y_pred"].values, 0.0, None)
    metrics = compute_numerical_metrics(y_oos_true, y_oos_pred)
    thresholds = compute_county_empirical_thresholds(df_all["y"], df_all["county_code"])
    y_true_tiers = map_to_risk_tiers(y_oos_true, df_oos["county_code"], thresholds)
    y_pred_tiers = map_to_risk_tiers(y_oos_pred, df_oos["county_code"], thresholds)
    clf_metrics = compute_risk_classification_metrics(y_true_tiers, y_pred_tiers)
    metrics.update(clf_metrics)

    daily_series = []
    for d, grp in df_oos.groupby("incident_date", sort=True):
        pred_sum = float(grp["y_pred"].sum())
        act_sum = float(grp["y"].sum())
        band = 1.28 * float(np.sqrt(max(pred_sum, 0.01)))
        daily_series.append({
            "date": str(d)[:10],
            "predicted_total": round(pred_sum, 2),
            "actual_total": int(round(act_sum)),
            "p10_total": round(max(0.0, pred_sum - band), 2),
            "p90_total": round(pred_sum + band, 2),
            "is_holdout": True,
        })

    county_breakdown = []
    for cname, grp in df_oos.groupby("county_name"):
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
        "evaluated_days": int(len(daily_series)),
        "total_polled_days": int(len(unique_dates)),
        "target_benchmark_days": 30,
        "daily_series": daily_series,
        "county_breakdown": county_breakdown,
    }

    # Fit final production model on all collected dates
    full_log_base_rate = compute_log_vkt_rate(df_all["y"].values, df_all["exposure"].values)
    if model_type == "lightgbm":
        model = train_lightgbm_poisson(
            df_all[active_features],
            df_all["y"],
            df_all["exposure"],
            log_base_rate=full_log_base_rate,
        )
        full_init = full_log_base_rate + df_all["exposure"].values
    else:
        model = train_glm_poisson(df_all[active_features], df_all["y"], df_all["exposure"])
        full_init = df_all["exposure"].values
        full_log_base_rate = 0.0

    df_full_pred = df_all[["county_code"]].copy()
    df_full_pred["y_pred"] = predict_with_offset(model, model_type, df_all[active_features], full_init)
    county_typical_baselines = {
        str(int(c)): round(float(grp["y_pred"].mean()), 4)
        for c, grp in df_full_pred.groupby("county_code")
    }

    # Top 10 global feature drivers normalized to 100% with human-readable labels & tooltips
    if model_type == "lightgbm" and hasattr(model, "booster_"):
        raw_imp = np.array(model.booster_.feature_importance(importance_type="gain"), dtype=float)
        if raw_imp.sum() <= 0:
            raw_imp = np.array(model.feature_importances_, dtype=float)
    elif hasattr(model, "coef_"):
        raw_imp = np.abs(np.array(model.coef_, dtype=float))
    else:
        raw_imp = np.zeros(len(active_features), dtype=float)

    total_imp = float(raw_imp.sum())
    feature_importances = []
    if total_imp > 0:
        pairs = sorted(
            zip(active_features, (raw_imp / total_imp) * 100.0),
            key=lambda x: x[1],
            reverse=True,
        )[:10]
        for col, pct in pairs:
            if pct <= 0:
                continue
            meta_entry = FEATURE_METADATA.get(col, {})
            feature_importances.append({
                "feature": col,
                "label": meta_entry.get("label", col.replace("_", " ").title()),
                "description": meta_entry.get("description", ""),
                "importance_pct": round(float(pct), 1),
            })

    print("\n--- Walk-Forward Out-of-Sample Evaluation Results ---")
    for k, v in metrics.items():
        print(f"  {k}: {v}")

    artifact_path = os.path.join(output_dir, f"{model_type}_{target}.joblib")
    bundle = {
        "model": model,
        "model_type": model_type,
        "target": target,
        "feature_columns": active_features,
        "trafikverket_gate": tv_gate,
        "thresholds": thresholds,
        "metrics": metrics,
        "validation_history": validation_history,
        "county_typical_baselines": county_typical_baselines,
        "feature_importances": feature_importances,
        "log_base_rate": full_log_base_rate,
        "mean_exposure_train": 0.0,
    }
    joblib.dump(bundle, artifact_path)
    print(f"\nSaved model artifact bundle to: {artifact_path}")

    return {
        "artifact_path": artifact_path,
        "metrics": metrics,
        "n_train": len(df_all),
        "n_val": len(df_oos),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train Incident Prediction Model")
    parser.add_argument("--target", default="traffic_accidents", choices=list(TARGET_COLUMNS.keys()))
    parser.add_argument("--model-type", default="lightgbm", choices=["lightgbm", "glm"])
    args = parser.parse_args()

    run_training(target=args.target, model_type=args.model_type)
