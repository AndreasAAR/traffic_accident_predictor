import json
from unittest.mock import MagicMock

from ingestion.scb_guest_nights_fetcher import (
    _load_manual_tillvaxtverket_overrides,
    build_monthly_tourism_rows,
    fetch_and_save_guest_nights,
    parse_scb_guest_nights_payload,
)


def test_parse_scb_guest_nights_and_build_rows():
    centroids = {"01": "Stockholm", "09": "Gotland"}
    populations = {"01": 2500000, "09": 60000}
    payload = {
        "data": [
            {"key": ["09", "2019M07"], "values": ["180000", "70.0"]},
            {"key": ["09", "2020M07"], "values": ["180000", "68.0"]},
            {"key": ["09", "2019M12"], "values": ["12000", "14.0"]},
            {"key": ["01", "2019M07"], "values": ["1500000", "65.0"]},
            {"key": ["09", "2019M01"], "values": ["..", ".."]},  # missing sentinel ignored
        ]
    }
    buckets = parse_scb_guest_nights_payload(payload, set(centroids.keys()))
    assert buckets[("09", 7)]["nights"] == [180000.0, 180000.0]
    assert buckets[("09", 1)]["nights"] == []

    rows = build_monthly_tourism_rows(buckets, centroids, populations)
    assert len(rows) == 24
    gotland_jul = [r for r in rows if r["county_code"] == "09" and r["month"] == 7][0]
    gotland_dec = [r for r in rows if r["county_code"] == "09" and r["month"] == 12][0]
    assert gotland_jul["guest_nights_per_1k_pop"] == 3000.0
    assert gotland_jul["tourism_seasonality_index"] > gotland_dec["tourism_seasonality_index"]


def test_manual_tillvaxtverket_override(tmp_path):
    csv_path = tmp_path / "tillvaxtverket_guest_nights_2025.csv"
    csv_path.write_text(
        "county_code,month,guest_nights,bed_occupancy_pct\n09,7,240000,74.5\n",
        encoding="utf-8",
    )
    overrides = _load_manual_tillvaxtverket_overrides(
        {"gotland": "09"}, manual_glob=str(tmp_path / "tillvaxtverket_guest_nights_*.csv")
    )
    assert overrides[("09", 7)] == {"nights": 240000.0, "occ": 74.5}

    rows = build_monthly_tourism_rows(
        {}, {"09": "Gotland"}, {"09": 60000}, manual_overrides=overrides
    )
    gotland_jul = [r for r in rows if r["county_code"] == "09" and r["month"] == 7][0]
    assert gotland_jul["avg_monthly_guest_nights"] == 240000.0
    assert gotland_jul["guest_nights_per_1k_pop"] == 4000.0


def test_fetch_and_save_guest_nights_mocked(tmp_path):
    centroids_csv = tmp_path / "centroids.csv"
    centroids_csv.write_text(
        "county_code,county_name,capital,centroid_lat,centroid_lon,police_region\n"
        "01,Stockholm,Stockholm,59.33,18.07,Stockholm\n"
        "09,Gotland,Visby,57.63,18.29,Stockholm\n",
        encoding="utf-8",
    )
    pop_json = tmp_path / "pop.json"
    pop_json.write_text(
        json.dumps([{"county_code": "01", "population": 2500000}, {"county_code": "09", "population": 60000}]),
        encoding="utf-8",
    )
    mock_session = MagicMock()
    mock_resp = MagicMock(status_code=200)
    mock_resp.json.return_value = {
        "data": [{"key": ["09", "2021M07"], "values": ["150000", "65.0"]}]
    }
    mock_session.post.return_value = mock_resp

    out_path = tmp_path / "tourism.json"
    fetch_and_save_guest_nights(
        output_path=str(out_path),
        session=mock_session,
        log_to_db=False,
        pop_path=str(pop_json),
        centroids_path=str(centroids_csv),
        manual_glob=str(tmp_path / "none_*.csv"),
    )
    with open(out_path, "r", encoding="utf-8") as f:
        saved = json.load(f)
    assert len(saved) == 24
