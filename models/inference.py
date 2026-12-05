import os
import sys
import json
import argparse
import joblib
import numpy as np
import pandas as pd
from typing import Dict, Any, Optional

from models.feature_store import load_forecast_features, FEATURE_COLUMNS
from models.evaluate import map_to_risk_tiers

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DEFAULT_MODEL_PATH = os.path.join(REPO_ROOT, "data", "models", "lightgbm_traffic_accidents.joblib")
DEFAULT_OUTPUT_JSON = os.path.join(REPO_ROOT, "data", "predictions", "forecast_risk_latest.json")
CALIBRATION_FILE = os.path.join(REPO_ROOT, "data", "predictions", "online_calibration.json")


def load_online_calibration(calibration_path: str = CALIBRATION_FILE) -> Dict[str, float]:
    """
    Loads regional adaptive calibration multipliers (alpha_i).
    Defaults to 1.0 (neutral) for all counties if not yet created.
    """
    if os.path.exists(calibration_path):
        try:
            with open(calibration_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def update_online_calibration(
    county_code: str,
    actual_count: float,
    predicted_count: float,
    learning_rate: float = 0.15,
    calibration_path: str = CALIBRATION_FILE,
) -> float:
    """
    Sequential Bayesian / EMA online error updater:
    alpha_{new} = (1 - lambda) * alpha_{old} + lambda * (y_actual + eps) / (y_pred + eps)
    Bounds alpha between 0.50x and 2.00x for stability.
    """
    calibrations = load_online_calibration(calibration_path)
    old_alpha = calibrations.get(str(county_code), 1.0)
    
    eps = 0.5
    observed_ratio = (actual_count + eps) / (predicted_count + eps)
    new_alpha = (1.0 - learning_rate) * old_alpha + learning_rate * observed_ratio
    new_alpha = round(float(np.clip(new_alpha, 0.50, 2.00)), 3)

    calibrations[str(county_code)] = new_alpha
    os.makedirs(os.path.dirname(calibration_path), exist_ok=True)
    with open(calibration_path, "w", encoding="utf-8") as f:
        json.dump(calibrations, f, indent=2)

    return new_alpha


def run_inference(
    model_path: str = DEFAULT_MODEL_PATH,
    output_json: Optional[str] = DEFAULT_OUTPUT_JSON,
    enable_calibration: bool = True,
) -> pd.DataFrame:
    """
    Executes forward 10-day batch risk scoring across all 21 Swedish counties,
    incorporating empirical STRADA baselines and online adaptive calibration.
    """
    if not os.path.exists(model_path):
        raise FileNotFoundError(f"Model bundle not found at {model_path}. Train model first.")

    bundle = joblib.load(model_path)
    model = bundle["model"]
    thresholds = bundle.get("thresholds", {})
    mean_exp_train = bundle.get("mean_exposure_train", 0.0)
    target = bundle.get("target", "traffic_accidents")

    print(f"Loaded {bundle.get('model_type', 'model')} for target '{target}'")
    X_forecast, exposure_offset, meta = load_forecast_features()

    # Inference with exposure offset
    init_score = exposure_offset.values - mean_exp_train
    if hasattr(model, "predict"):
        try:
            raw_preds = model.predict(X_forecast, init_score=init_score)
        except TypeError:
            raw_preds = model.predict(X_forecast)
    else:
        raise ValueError("Loaded model does not have a predict method.")

    raw_preds = np.clip(raw_preds, 0.0, None)

    # Apply adaptive calibration multipliers if enabled
    calibrations = load_online_calibration() if enable_calibration else {}
    calib_multipliers = np.array([
        calibrations.get(str(c), 1.0) for c in meta["county_code"]
    ])
    final_preds = np.round(raw_preds * calib_multipliers, 2)

    tiers = map_to_risk_tiers(final_preds, meta["county_code"], thresholds)

    results = meta.copy()
    results["raw_predicted_incidents"] = np.round(raw_preds, 2)
    results["calibration_multiplier"] = np.round(calib_multipliers, 2)
    results["predicted_incidents"] = final_preds
    results["risk_tier"] = tiers
    results["target"] = target

    # STRADA 19-Year Baseline Comparison & Relative Risk Multipliers
    daily_base = results["daily_baseline_rate"].values.astype(float)
    results["daily_baseline"] = np.round(daily_base, 2)
    risk_ratios = np.round(final_preds / np.clip(daily_base, 0.05, None), 2)
    results["relative_risk_ratio"] = risk_ratios
    results["risk_pct_change"] = np.round((risk_ratios - 1.0) * 100.0, 1)

    # Weather preview fields for UI cards and map popups
    results["avg_temp_c"] = X_forecast["avg_temperature_c"].values
    results["precip_mm"] = X_forecast["total_precipitation_mm"].values
    results["wind_gust_ms"] = X_forecast["max_wind_gust_ms"].values
    results["halka_transition"] = X_forecast["is_freezing_transition"].values
    results["prev_day_temp_c"] = X_forecast["prev_day_temp_c"].values
    results["temp_change_24h"] = X_forecast["temp_change_24h"].values

    if output_json:
        os.makedirs(os.path.dirname(output_json), exist_ok=True)
        payload = {
            "model_target": target,
            "generated_at": pd.Timestamp.now().isoformat(),
            "predictions": results.to_dict(orient="records"),
        }
        with open(output_json, "w", encoding="utf-8") as f:
            json.dump(payload, f, default=str, indent=2, ensure_ascii=False)
        print(f"Saved forward risk predictions to: {output_json}")

    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run 10-Day Incident Risk Inference")
    parser.add_argument("--model-path", default=DEFAULT_MODEL_PATH)
    parser.add_argument("--output-json", default=DEFAULT_OUTPUT_JSON)
    args = parser.parse_args()

    df_preds = run_inference(model_path=args.model_path, output_json=args.output_json)
    print("\n--- 10-Day Regional Risk Forecast Sample with Baseline Multipliers ---")
    print(df_preds[[
        "forecast_date", "county_name", "daily_baseline", "predicted_incidents",
        "relative_risk_ratio", "risk_pct_change", "risk_tier"
    ]].head(10).to_string())
