import pytest
import os
from visualization.export_static_map import build_risk_map


def test_build_risk_map(tmp_path):
    output_html = str(tmp_path / "test_map.html")
    res = build_risk_map(output_html=output_html)
    assert os.path.exists(res)
    assert os.path.getsize(res) > 1000

    with open(res, "r", encoding="utf-8") as f:
        html = f.read()

    assert "Sweden Counties Incident Risk" in html
    assert "Swedish Traffic Incident Risk" in html
    assert "Stockholm" in html
    assert "prefers-color-scheme: dark" in html
    assert "data-theme" in html
    assert "data-embed" in html
    assert "10-Day Incident Forecast" in html
    assert "Forecast vs. Actual Track Record" in html
    assert "Observed Crash Profile" in html
    assert "info-tip" in html
    assert "accidents" in html
    assert "blockages" in html
    assert "Work in Progress" in html
    assert "Live Road State (Trafikverket)" in html
    assert "trafikverketLive" in html
    assert "35-Day Trafikverket Road-State Auto-Gate" in html
    assert "strada" not in html.lower()
    assert "centroid_lat" not in html


def test_export_manifest(tmp_path):
    import json
    from visualization.export_static_map import export_manifest

    output_manifest = str(tmp_path / "manifest.json")
    res = export_manifest(output_manifest=output_manifest)
    assert os.path.exists(res)

    with open(res, "r", encoding="utf-8") as f:
        data = json.load(f)

    assert data["id"] == "traffic-accident-predictor"
    assert "coordinates" in data
    assert "git_remote" in data["coordinates"]
    assert "metrics" in data
    assert data["metrics"]["counties_covered"] == 21
    assert data["metrics"]["automated_test_count"] >= 50

