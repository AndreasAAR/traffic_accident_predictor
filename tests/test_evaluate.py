import pytest
import numpy as np
import pandas as pd
from models.evaluate import (
    poisson_deviance,
    compute_numerical_metrics,
    compute_county_empirical_thresholds,
    map_to_risk_tiers,
    compute_risk_classification_metrics,
)


def test_poisson_deviance_perfect_prediction():
    y_true = np.array([1.0, 2.0, 5.0, 0.0])
    y_pred = np.array([1.0, 2.0, 5.0, 0.0])
    dev = poisson_deviance(y_true, y_pred)
    assert pytest.approx(dev, abs=1e-5) == 0.0


def test_poisson_deviance_positive_penalty():
    y_true = np.array([1.0, 4.0])
    y_pred = np.array([2.0, 2.0])
    dev = poisson_deviance(y_true, y_pred)
    assert dev > 0.0


def test_compute_numerical_metrics():
    y_true = np.array([2.0, 4.0, 6.0])
    y_pred = np.array([2.0, 4.0, 6.0])
    metrics = compute_numerical_metrics(y_true, y_pred)
    assert metrics["rmse"] == 0.0
    assert metrics["mae"] == 0.0
    assert metrics["poisson_deviance"] == 0.0


def test_map_to_risk_tiers():
    county_codes = pd.Series(["01", "01", "01", "01"])
    thresholds = {"01": (1.0, 3.0, 5.0)}
    y_values = np.array([0.5, 2.0, 4.0, 8.0])

    tiers = map_to_risk_tiers(y_values, county_codes, thresholds)
    assert list(tiers) == ["LOW", "MODERATE", "HIGH", "SEVERE"]


def test_compute_risk_classification_metrics():
    y_true = np.array(["LOW", "HIGH", "SEVERE", "SEVERE"])
    y_pred = np.array(["LOW", "HIGH", "SEVERE", "MODERATE"])
    metrics = compute_risk_classification_metrics(y_true, y_pred)
    assert "risk_tier_f1_macro" in metrics
    assert "severe_risk_recall" in metrics
    assert metrics["severe_risk_recall"] == 0.5
