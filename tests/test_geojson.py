import os
import json
import pytest

GEOJSON_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "sveriges-lan.geojson")

def test_sveriges_lan_geojson_exists_and_valid():
    """Verify that sveriges-lan.geojson exists and contains 21 Swedish counties."""
    assert os.path.exists(GEOJSON_PATH), "data/sveriges-lan.geojson must exist"
    
    with open(GEOJSON_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
        
    assert data.get("type") == "FeatureCollection"
    features = data.get("features", [])
    assert len(features) == 21, f"Expected 21 counties, found {len(features)}"
    
    # Check that each feature has valid county metadata and Polygon/MultiPolygon geometry
    for feature in features:
        props = feature.get("properties", {})
        assert "name" in props or "id" in props, "Feature missing name or id property"
        geom = feature.get("geometry", {})
        assert geom.get("type") in ["Polygon", "MultiPolygon"]
        coords = geom.get("coordinates", [])
        assert len(coords) > 0
