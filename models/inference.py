import os
import sys
import json
import math
import argparse
import joblib
import numpy as np
import pandas as pd
from typing import Dict, Any, Optional

from models.feature_store import (
    load_forecast_features,
    load_observed_crash_profile,
    load_historical_crash_shares,
    load_latest_trafikverket_snapshot,
    FEATURE_COLUMNS,
    TRAFIKVERKET_MIN_ARCHIVED_DAYS,
    TRAFIKVERKET_FEATURE_COLUMNS,
)
from models.train_predictor import predict_with_offset

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DEFAULT_MODEL_PATH = os.path.join(REPO_ROOT, "data", "models", "lightgbm_traffic_accidents.joblib")
DEFAULT_OUTPUT_JSON = os.path.join(REPO_ROOT, "data", "predictions", "forecast_risk_latest.json")
CALIBRATION_FILE = os.path.join(REPO_ROOT, "data", "predictions", "online_calibration.json")


def _poisson_quantile(lam: float, q: float) -> int:
    """Exact Poisson integer quantile via cumulative probability sum (no scipy required)."""
    if lam <= 0.0:
        return 0
    lam_c = min(lam, 500.0)
    pmf = math.exp(-lam_c)
    cdf = pmf
    k = 0
    while cdf < q and k < 1000:
        k += 1
        pmf *= lam_c / k
        cdf += pmf
    return k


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


def build_calm_weather_features(X_df: pd.DataFrame) -> pd.DataFrame:
    """
    Returns a counterfactual copy of X_df preserving calendar, daylight, fleet, and prior features
    while setting meteorological and 24h lag features to calm, dry reference conditions.
    """
    X_calm = X_df.copy()
    calm_defaults = {
        "avg_temperature_c": 10.0,
        "min_temperature_c": 7.0,
        "max_temperature_c": 13.0,
        "total_precipitation_mm": 0.0,
        "max_wind_speed_ms": 3.0,
        "max_wind_gust_ms": 6.0,
        "avg_relative_humidity_pct": 65.0,
        "min_visibility_km": 25.0,
        "freezing_precip_hours": 0,
        "wind_gust_hazard_hours": 0,
        "near_freezing_humidity_hours": 0,
        "is_freezing_transition": 0,
        "road_ice_risk_index": 0.0,
        "is_heavy_snow_alert": 0,
        "is_high_wind_alert": 0,
        "is_low_visibility_alert": 0,
        "prev_day_temp_c": 10.0,
        "temp_change_24h": 0.0,
        "prev_day_precip_mm": 0.0,
        "is_ground_freeze_retention": 0,
        "tv_asphalt_minus_air_c": 0.0,
        "tv_subzero_asphalt_share": 0.0,
        "tv_rc_hazard_share": 0.0,
    }
    for col, val in calm_defaults.items():
        if col in X_calm.columns:
            X_calm[col] = val
    return X_calm


def map_weather_effect_to_tier(pct: float) -> str:
    """Maps relative risk percentage vs. county average to a consistent operational tier."""
    if pct <= 5.0:
        return "LOW"
    if pct <= 20.0:
        return "MODERATE"
    if pct <= 40.0:
        return "HIGH"
    return "SEVERE"


def run_inference(
    model_path: str = DEFAULT_MODEL_PATH,
    output_json: Optional[str] = DEFAULT_OUTPUT_JSON,
    enable_calibration: bool = True,
) -> pd.DataFrame:
    """
    Executes forward 10-day batch incident load scoring across all 21 Swedish counties,
    using driven VKT exposure offsets, integer Poisson callout ranges, road-blockage estimates,
    and per-100M-km risk intensity.
    """
    if not os.path.exists(model_path):
        raise FileNotFoundError(f"Model bundle not found at {model_path}. Train model first.")

    bundle = joblib.load(model_path)
    model = bundle["model"]
    model_type = bundle.get("model_type", "lightgbm")
    target = bundle.get("target", "traffic_accidents")
    active_features = bundle.get("feature_columns", FEATURE_COLUMNS)

    print(f"Loaded {model_type} for target '{target}'")
    X_forecast, exposure_offset, meta = load_forecast_features(feature_columns=active_features)

    # Exact exposure + base-rate anchor (with backward compatibility fallback)
    if "log_base_rate" in bundle:
        init_score = float(bundle["log_base_rate"]) + exposure_offset.values
    else:
        mean_exp_train = float(bundle.get("mean_exposure_train", 0.0))
        init_score = exposure_offset.values - mean_exp_train

    raw_preds = predict_with_offset(model, model_type, X_forecast, init_score)
    calm_raw_preds = predict_with_offset(
        model, model_type, build_calm_weather_features(X_forecast), init_score
    )

    typical_map = bundle.get("county_typical_baselines", {}) or {}
    typical_raw_base = np.array([
        float(typical_map.get(str(int(c)), calm_val))
        for c, calm_val in zip(meta["county_code"], calm_raw_preds)
    ])

    calibrations = load_online_calibration() if enable_calibration else {}
    calib_multipliers = np.array([
        calibrations.get(str(c), 1.0) for c in meta["county_code"]
    ])
    final_preds = raw_preds * calib_multipliers
    calm_final_preds = calm_raw_preds * calib_multipliers
    typical_final_base = typical_raw_base * calib_multipliers

    # Observed blockage rate from full-text Polisen articles (default ~18.5%)
    try:
        crash_profile = load_observed_crash_profile()
    except Exception:
        crash_profile = {"total_articles": 0, "blockage_share_pct": 18.5, "vehicle_breakdown": []}
    blockage_rate = float(crash_profile.get("blockage_share_pct", 18.5)) / 100.0
    if blockage_rate <= 0:
        blockage_rate = 0.185

    overall_ratios = raw_preds / np.clip(typical_raw_base, 1e-4, None)
    overall_risk_pct = np.round((overall_ratios - 1.0) * 100.0, 1)
    baseline_context_pct = np.round((calm_raw_preds / np.clip(typical_raw_base, 1e-4, None) - 1.0) * 100.0, 1)
    weather_effect_pct = np.round((raw_preds / np.clip(calm_raw_preds, 1e-4, None) - 1.0) * 100.0, 1)
    tiers = [map_weather_effect_to_tier(float(pct)) for pct in overall_risk_pct]

    daily_million_vkt = (
        meta["daily_million_vkt"].values.astype(float)
        if "daily_million_vkt" in meta.columns
        else np.maximum(np.exp(exposure_offset.values) / 1e6, 0.01)
    )

    results = meta.copy()
    results["raw_predicted_incidents"] = np.round(raw_preds, 2)
    results["calibration_multiplier"] = np.round(calib_multipliers, 2)
    results["predicted_incidents"] = np.round(final_preds, 2)
    results["p10_incidents"] = [_poisson_quantile(float(v), 0.10) for v in final_preds]
    results["p90_incidents"] = [_poisson_quantile(float(v), 0.90) for v in final_preds]
    results["expected_blockages"] = np.round(final_preds * blockage_rate, 2)
    results["daily_million_vkt"] = np.round(daily_million_vkt, 2)
    results["accidents_per_100m_vkt"] = np.round((final_preds / np.maximum(daily_million_vkt, 0.01)) * 100.0, 2)
    results["calm_weather_baseline"] = np.round(calm_final_preds, 2)
    results["daily_baseline"] = np.round(typical_final_base, 2)
    results["relative_risk_ratio"] = np.round(overall_ratios, 2)
    results["overall_risk_pct"] = overall_risk_pct
    results["baseline_context_pct"] = baseline_context_pct
    results["weather_effect_pct"] = weather_effect_pct
    results["risk_pct_change"] = overall_risk_pct
    results["risk_tier"] = tiers
    results["target"] = target

    # Preview conditions for map popups
    results["daylight_hours"] = X_forecast["daylight_hours"].values
    results["avg_temp_c"] = X_forecast["avg_temperature_c"].values
    results["min_temp_c"] = X_forecast["min_temperature_c"].values
    results["precip_mm"] = X_forecast["total_precipitation_mm"].values
    results["wind_gust_ms"] = X_forecast["max_wind_gust_ms"].values
    results["halka_transition"] = X_forecast["is_freezing_transition"].values
    results["road_ice_risk_index"] = X_forecast["road_ice_risk_index"].values
    results["prev_day_temp_c"] = X_forecast["prev_day_temp_c"].values
    results["temp_change_24h"] = X_forecast["temp_change_24h"].values

    if output_json:
        os.makedirs(os.path.dirname(output_json), exist_ok=True)
        hist_shares = load_historical_crash_shares()
        trafikverket_live = load_latest_trafikverket_snapshot()
        default_gate = {
            "active": False,
            "archived_days": 0,
            "min_days": TRAFIKVERKET_MIN_ARCHIVED_DAYS,
            "features": list(TRAFIKVERKET_FEATURE_COLUMNS),
        }
        payload = {
            "model_target": target,
            "generated_at": pd.Timestamp.now().isoformat(),
            "metrics": bundle.get("metrics", {}),
            "track_record": bundle.get("validation_history", {}),
            "feature_importances": bundle.get("feature_importances", []),
            "crash_profile": crash_profile,
            "historical_crash_shares": hist_shares,
            "trafikverket_gate": bundle.get("trafikverket_gate", default_gate),
            "trafikverket_live": trafikverket_live,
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
    print("\n--- 10-Day Regional Operational Accident Load Sample ---")
    print(df_preds[[
        "forecast_date", "county_name", "predicted_incidents", "p10_incidents",
        "p90_incidents", "expected_blockages", "accidents_per_100m_vkt", "risk_tier"
    ]].head(10).to_string())
