import pytest
import os
import tempfile
import pandas as pd
from models.train_predictor import run_training
from models.inference import run_inference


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
    assert "risk_tier" in df_preds.columns
    assert "daily_baseline" in df_preds.columns
    assert "relative_risk_ratio" in df_preds.columns
    assert "risk_pct_change" in df_preds.columns
    # Check non-negativity
    assert (df_preds["predicted_incidents"] >= 0).all()
    assert (df_preds["daily_baseline"] >= 0).all()
    assert (df_preds["relative_risk_ratio"] >= 0).all()
    # Check valid risk tiers
    valid_tiers = {"LOW", "MODERATE", "HIGH", "SEVERE"}
    assert set(df_preds["risk_tier"].unique()).issubset(valid_tiers)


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
