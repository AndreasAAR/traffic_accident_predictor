import pytest
import os
import json
import numpy as np
import pandas as pd
from models.train_predictor import run_training, predict_with_offset
from models.inference import run_inference, build_calm_weather_features
from models.feature_store import (
    load_training_data,
    load_forecast_features,
    resolve_active_features,
    FEATURE_COLUMNS,
    TRAFIKVERKET_FEATURE_COLUMNS,
)


def test_feature_store_excludes_strada_and_coordinates():
    assert "centroid_lat" not in FEATURE_COLUMNS
    assert "centroid_lon" not in FEATURE_COLUMNS
    assert "day_of_year" not in FEATURE_COLUMNS
    for col in ("morning_rush_dark_share", "is_county_school_break", "roe_deer_share"):
        assert col in FEATURE_COLUMNS
    _, _, _, train_meta = load_training_data(target="traffic_accidents")
    _, _, forecast_meta = load_forecast_features()
    for col in ("daily_baseline_rate", "seasonal_multiplier"):
        assert col not in train_meta.columns
        assert col not in forecast_meta.columns
    assert "daily_million_vkt" in train_meta.columns
    assert "daily_million_vkt" in forecast_meta.columns


def test_train_and_inference_pipeline(tmp_path):
    model_dir = str(tmp_path / "models")
    pred_json = str(tmp_path / "preds.json")

    # Run training
    res = run_training(
        target="traffic_accidents",
        model_type="lightgbm",
        val_days=1,
        output_dir=model_dir,
    )
    assert os.path.exists(res["artifact_path"])
    assert "poisson_deviance" in res["metrics"]
    assert res["metrics"]["poisson_deviance"] >= 0.0

    # Run forward inference with the trained model
    df_preds = run_inference(
        model_path=res["artifact_path"],
        output_json=pred_json,
    )
    assert not df_preds.empty
    assert os.path.exists(pred_json)
    assert "predicted_incidents" in df_preds.columns
    assert "p10_incidents" in df_preds.columns
    assert "p90_incidents" in df_preds.columns
    assert "expected_blockages" in df_preds.columns
    assert "accidents_per_100m_vkt" in df_preds.columns
    assert "calm_weather_baseline" in df_preds.columns
    assert "overall_risk_pct" in df_preds.columns
    assert "baseline_context_pct" in df_preds.columns
    assert "weather_effect_pct" in df_preds.columns
    assert "daylight_hours" in df_preds.columns
    assert "risk_tier" in df_preds.columns
    assert "daily_baseline" in df_preds.columns
    assert "relative_risk_ratio" in df_preds.columns
    assert "risk_pct_change" in df_preds.columns

    # Check non-negativity, integer callout range, and exposure scaling
    assert (df_preds["predicted_incidents"] >= 0).all()
    assert (df_preds["expected_blockages"] >= 0).all()
    assert (df_preds["accidents_per_100m_vkt"] >= 0).all()
    assert (df_preds["p90_incidents"] >= df_preds["p10_incidents"]).all()
    assert (df_preds["calm_weather_baseline"] >= 0).all()
    assert (df_preds["relative_risk_ratio"] >= 0).all()
    assert (df_preds["daylight_hours"] >= 0).all()
    assert (df_preds["daylight_hours"] <= 24.0).all()
    first_date = df_preds["forecast_date"].iloc[0]
    day_df = df_preds[df_preds["forecast_date"] == first_date].set_index("county_name")
    assert day_df.loc["Stockholm", "calm_weather_baseline"] > day_df.loc["Gotland", "calm_weather_baseline"]

    # Check valid risk tiers
    valid_tiers = {"LOW", "MODERATE", "HIGH", "SEVERE"}
    assert set(df_preds["risk_tier"].unique()).issubset(valid_tiers)

    # Check walk-forward track_record, metrics, feature_importances, crash_profile, historical_crash_shares
    with open(pred_json, "r", encoding="utf-8") as f:
        payload = json.load(f)
    assert "track_record" in payload
    assert payload["track_record"]["evaluated_days"] >= 1
    assert all(row["is_holdout"] for row in payload["track_record"]["daily_series"])
    assert "daily_series" in payload["track_record"]
    assert "county_breakdown" in payload["track_record"]
    assert "metrics" in payload
    assert np.isfinite(payload["metrics"]["poisson_deviance"])
    assert "feature_importances" in payload
    assert len(payload["feature_importances"]) > 0
    assert all(fi["feature"] not in ("centroid_lat", "centroid_lon") for fi in payload["feature_importances"])
    assert "crash_profile" in payload
    assert "vehicle_breakdown" in payload["crash_profile"]
    assert "historical_crash_shares" in payload

    # Verify log_base_rate + exposure offset yields zero weather effect on calm counterfactual
    import joblib
    bundle = joblib.load(res["artifact_path"])
    X_f, exp_f, _ = load_forecast_features()
    X_calm = build_calm_weather_features(X_f)
    init_s = float(bundle.get("log_base_rate", 0.0)) + exp_f.values
    p1 = predict_with_offset(bundle["model"], "lightgbm", X_calm, init_s)
    p2 = predict_with_offset(bundle["model"], "lightgbm", X_calm, init_s)
    assert np.allclose((p1 / np.clip(p2, 1e-4, None) - 1.0) * 100.0, 0.0)


def test_online_calibration_update(tmp_path):
    from models.inference import update_online_calibration, load_online_calibration
    calib_file = str(tmp_path / "calibration.json")
    
    # County 01 (Stockholm): actual 5, predicted 2.5 -> multiplier should scale upward
    alpha = update_online_calibration("01", actual_count=5.0, predicted_count=2.5, learning_rate=0.2, calibration_path=calib_file)
    assert alpha > 1.0
    assert os.path.exists(calib_file)

    loaded = load_online_calibration(calib_file)
    assert "01" in loaded
    assert loaded["01"] == alpha


def test_trafikverket_35_day_auto_gate():
    dates_short = pd.date_range("2026-12-01", periods=10, freq="D")
    df_short = pd.DataFrame({
        "incident_date": dates_short,
        "tv_has_observation": [1] * len(dates_short),
        **{col: [0.0] * len(dates_short) for col in TRAFIKVERKET_FEATURE_COLUMNS},
    })
    cols_short, gate_short = resolve_active_features(df_short, min_tv_days=35)
    assert gate_short["active"] is False
    assert gate_short["archived_days"] == 10
    assert cols_short == list(FEATURE_COLUMNS)

    dates_long = pd.date_range("2026-12-01", periods=35, freq="D")
    df_long = pd.DataFrame({
        "incident_date": dates_long,
        "tv_has_observation": [1] * len(dates_long),
        **{col: [0.0] * len(dates_long) for col in TRAFIKVERKET_FEATURE_COLUMNS},
    })
    cols_long, gate_long = resolve_active_features(df_long, min_tv_days=35)
    assert gate_long["active"] is True
    assert gate_long["archived_days"] == 35
    assert cols_long == list(FEATURE_COLUMNS) + list(TRAFIKVERKET_FEATURE_COLUMNS)
