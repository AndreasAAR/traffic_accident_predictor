import pytest
import os
import pandas as pd
from models.feature_store import (
    load_training_data,
    load_forecast_features,
    FEATURE_COLUMNS,
    TARGET_COLUMNS,
)


def test_load_training_data():
    X, y, exposure, meta = load_training_data(target="traffic_accidents")
    assert not X.empty
    assert len(X) == len(y) == len(exposure) == len(meta)
    for col in FEATURE_COLUMNS:
        assert col in X.columns
    assert "incident_date" in meta.columns
    assert "county_code" in meta.columns
    # Check non-negativity of target counts
    assert (y >= 0).all()
    # Check exposure offset is reasonable (> 0)
    assert (exposure > 0).all()


def test_load_training_data_invalid_target():
    with pytest.raises(ValueError):
        load_training_data(target="non_existent_target")


def test_load_forecast_features():
    X_fc, exp, meta = load_forecast_features()
    assert not X_fc.empty
    assert len(X_fc) == len(exp) == len(meta)
    for col in FEATURE_COLUMNS:
        assert col in X_fc.columns
    assert "forecast_date" in meta.columns
    assert "county_code" in meta.columns
