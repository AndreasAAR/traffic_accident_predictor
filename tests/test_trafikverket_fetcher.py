import datetime as dt
import json
from unittest.mock import MagicMock

from ingestion.trafikverket_fetcher import (
    aggregate_road_conditions,
    aggregate_situations,
    aggregate_weather_measurepoints,
    assign_nearest_county,
    fetch_and_save_trafikverket,
    load_county_centroids,
    parse_wkt_point,
)


def test_parse_wkt_point_and_nearest_county():
    assert parse_wkt_point("POINT (18.04221 59.38437)") == (59.38437, 18.04221)
    assert parse_wkt_point("invalid") is None
    assert parse_wkt_point(None) is None

    centroids = load_county_centroids()
    assert assign_nearest_county(59.38437, 18.04221, centroids) == "01"  # Stockholm
    assert assign_nearest_county(55.61, 13.01, centroids) == "12"        # Skåne


def test_aggregate_weather_measurepoints_computes_subzero_and_offset():
    centroids = [
        {"county_code": "01", "county_name": "Stockholm", "centroid_lat": 59.33, "centroid_lon": 18.07},
        {"county_code": "12", "county_name": "Skåne", "centroid_lat": 55.60, "centroid_lon": 13.00},
    ]
    stations = [
        {
            "Geometry": {"WGS84": "POINT (18.04 59.38)"},
            "Observation": {
                "Air": {"Temperature": {"Value": 2.0}},
                "Surface": {"Temperature": {"Value": -1.0}, "Grip": {"Value": 0.45}, "Ice": True},
            },
        },
        {
            "Geometry": {"WGS84": "POINT (18.10 59.30)"},
            "Observation": {
                "Air": {"Temperature": {"Value": 3.0}},
                "Surface": {"Temperature": {"Value": 1.0}, "Grip": {"Value": 0.80}},
            },
        },
    ]
    agg = aggregate_weather_measurepoints(stations, centroids)
    sthlm = agg["01"]
    assert sthlm["rwis_station_count"] == 2
    assert sthlm["rwis_subzero_asphalt_stations"] == 1
    assert sthlm["rwis_ice_station_count"] == 1
    assert sthlm["rwis_min_asphalt_temp_c"] == -1.0
    assert sthlm["rwis_mean_asphalt_temp_c"] == 0.0
    assert sthlm["rwis_mean_asphalt_minus_air_c"] == -2.5
    assert sthlm["rwis_min_road_grip"] == 0.45
    assert agg["12"]["rwis_station_count"] == 0


def test_aggregate_road_conditions_hazard_share():
    valid = {"01", "24"}
    rcs = [
        {"CountyNo": [24], "ConditionCode": 2},
        {"CountyNo": [24], "ConditionCode": 4},
        {"CountyNo": [24], "ConditionCode": 1},
        {"CountyNo": [99], "ConditionCode": 4},  # unknown ignored
    ]
    agg = aggregate_road_conditions(rcs, valid)
    assert agg["24"]["rc_total_segments"] == 3
    assert agg["24"]["rc_difficult_segments"] == 1
    assert agg["24"]["rc_ice_snow_segments"] == 1
    assert agg["24"]["rc_hazard_share"] == round(2 / 3, 4)
    assert agg["01"]["rc_total_segments"] == 0


def test_aggregate_situations_deduplicates_and_excludes_olycka():
    valid = {"01", "22"}
    ref_date = dt.date(2026, 12, 6)
    sits = [
        {
            "Deviation": [
                {
                    "Id": "DEV_1",
                    "MessageType": "Vägarbete",
                    "SeverityCode": 4,
                    "NumberOfLanesRestricted": 1,
                    "CountyNo": [22],
                    "StartTime": "2026-12-01T00:00:00+01:00",
                    "EndTime": "2026-12-20T23:59:00+01:00",
                },
                {
                    "Id": "DEV_1",  # duplicate across situations
                    "MessageType": "Vägarbete",
                    "SeverityCode": 4,
                    "CountyNo": [22],
                },
                {
                    "Id": "DEV_2",
                    "MessageType": "Olycka",  # must be ignored
                    "SeverityCode": 5,
                    "CountyNo": [1],
                },
                {
                    "Id": "DEV_3",
                    "MessageType": "Hinder",
                    "SeverityCode": 3,
                    "CountyNo": [1],
                },
            ]
        }
    ]
    agg = aggregate_situations(sits, valid, ref_date=ref_date)
    assert agg["22"]["active_roadworks_count"] == 1
    assert agg["22"]["severe_roadworks_count"] == 1
    assert agg["22"]["scheduled_roadworks_10d"] == 1
    assert agg["01"]["active_roadworks_count"] == 0
    assert agg["01"]["active_obstacles_count"] == 1


def test_fetch_and_save_idempotent_and_skips_without_key(tmp_path):
    assert fetch_and_save_trafikverket(output_dir=str(tmp_path), api_key="", log_to_db=False) is None

    mock_session = MagicMock()
    r1 = MagicMock(status_code=200)
    r1.json.return_value = {"RESPONSE": {"RESULT": [{"WeatherMeasurepoint": []}]}}
    r2 = MagicMock(status_code=200)
    r2.json.return_value = {"RESPONSE": {"RESULT": [{"RoadCondition": []}]}}
    r3 = MagicMock(status_code=200)
    r3.json.return_value = {"RESPONSE": {"RESULT": [{"Situation": []}]}}
    mock_session.post.side_effect = [r1, r2, r3, r1, r2, r3]

    now = dt.datetime(2026, 12, 6, 21, 15, tzinfo=dt.timezone.utc)
    out_path = fetch_and_save_trafikverket(
        output_dir=str(tmp_path), now_utc=now, session=mock_session, log_to_db=False, api_key="test-key"
    )
    assert out_path is not None
    # Re-run within the same hour -> idempotent single snapshot entry
    fetch_and_save_trafikverket(
        output_dir=str(tmp_path), now_utc=now, session=mock_session, log_to_db=False, api_key="test-key"
    )
    with open(out_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    assert len(data) == 1
    assert len(data[0]["counties"]) == 21
