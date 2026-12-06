import os
import json
import pytest
from unittest.mock import patch, MagicMock
from ingestion.polisen_article_fetcher import (
    extract_article_payload,
    extract_vehicle_signals,
    fetch_and_save_articles,
    enrich_cached_articles,
    backfill_stored_event_articles
)

SAMPLE_TRAFFIC_ARTICLE_HTML = """
<!DOCTYPE html>
<html>
<head><title>17 oktober 08.15, Trafikolycka, Linköping | Polisen</title></head>
<body>
    <div class="event-page editorial-content">
        <h1>17 oktober 08.15, Trafikolycka, Linköping</h1>
        <p class="preamble">Kollision mellan personbil och lastbil på E4 i höjd med Linghem.</p>
        <div class="event-content">
            <div class="text-body editorial-html">
                <p>Larm inkommer om en seriekrock på E4 norrgående. Vägen är helt avstängd under bärgningsarbete.</p>
                <p>Polis och ambulans på plats. En person har förts till sjukhus med allvarligt skadad status.</p>
                <p>Det råder kraftig halka och snömodd på platsen vilket försvårar trafiksituationen.</p>
            </div>
            <div class="page-meta-data">
                <dl>
                    <dt>Text av</dt>
                    <dd>Vakthavande befäl</dd>
                    <dt>Publicerad</dt>
                    <dd><time datetime="2026-10-17T08:20:00">17 oktober 2026 08.20</time></dd>
                </dl>
            </div>
        </div>
    </div>
</body>
</html>
"""

def test_extract_article_payload_traffic_details():
    payload = extract_article_payload(SAMPLE_TRAFFIC_ARTICLE_HTML)
    assert payload["title"] == "17 oktober 08.15, Trafikolycka, Linköping"
    assert payload["author"] == "Vakthavande befäl"
    assert payload["published_datetime"] == "2026-10-17T08:20:00"
    assert payload["has_traffic_incident"] is True
    assert payload["has_injury"] is True
    assert payload["has_road_blockage"] is True
    assert payload["mentions_weather"] is True
    assert "E4" in payload["extracted_roads"]
    assert len(payload["traffic_snippets"]) >= 1
    assert payload["vehicle_types"] == ["heavy_truck", "passenger_car"]
    assert payload["has_heavy_vehicle"] is True
    assert payload["has_vulnerable_road_user"] is False
    assert payload["is_multi_vehicle_type"] is True


def test_extract_vehicle_signals_categories_and_false_positive_guards():
    # Light truck should map to passenger_car, NOT heavy_truck
    light_truck = extract_vehicle_signals("Kollision mellan lätt lastbil och cyklist i centrala Uppsala.")
    assert light_truck["vehicle_types"] == ["bicycle_scooter", "passenger_car"]
    assert light_truck["has_heavy_vehicle"] is False
    assert light_truck["has_vulnerable_road_user"] is True
    assert light_truck["is_multi_vehicle_type"] is True

    # Place names (busshållplats, busstorget, cykelbana, övergångsställe) must not falsely trigger types
    place_only = extract_vehicle_signals(
        "Singelolycka i höjd med busstorget vid en busshållplats nära cykelbana och övergångsställe."
    )
    assert place_only["vehicle_types"] == []
    assert place_only["has_heavy_vehicle"] is False
    assert place_only["has_vulnerable_road_user"] is False

    # A-traktor, moped, pedestrian, bus, rail
    mixed = extract_vehicle_signals("A-traktor, buss, mopedist, fotgängare och spårvagn inblandade.")
    assert set(mixed["vehicle_types"]) == {
        "bus",
        "motorcycle_moped",
        "pedestrian",
        "rail",
        "tractor_work_vehicle",
    }
    assert mixed["has_heavy_vehicle"] is True
    assert mixed["has_vulnerable_road_user"] is True
    assert mixed["is_multi_vehicle_type"] is True


def test_enrich_cached_articles_offline_idempotent(tmp_path):
    output_dir = tmp_path / "polisen"
    output_dir.mkdir()

    events_file = output_dir / "polisen_events_2026_12.json"
    with open(events_file, "w", encoding="utf-8") as f:
        json.dump(
            [
                {
                    "id": 2001,
                    "summary": "Elsparkcyklist påkörd av personbil.",
                }
            ],
            f,
            ensure_ascii=False,
        )

    articles_file = output_dir / "polisen_articles_2026_12.json"
    with open(articles_file, "w", encoding="utf-8") as f:
        json.dump(
            [
                {
                    "parent_event_id": 2001,
                    "parent_event_name": "05 december 08.00, Trafikolycka, Malmö",
                    "title": "05 december 08.00, Trafikolycka, Malmö",
                    "preamble": "",
                    "body_text": "Ambulans larmad till platsen.",
                }
            ],
            f,
            ensure_ascii=False,
        )

    first = enrich_cached_articles(data_dir=str(output_dir))
    assert first["files_updated"] == 1
    assert first["total_records"] == 1

    with open(articles_file, "r", encoding="utf-8") as f:
        enriched = json.load(f)
    assert enriched[0]["vehicle_types"] == ["bicycle_scooter", "passenger_car"]
    assert enriched[0]["has_vulnerable_road_user"] is True
    assert enriched[0]["is_multi_vehicle_type"] is True

    # Second run is a strict no-op
    second = enrich_cached_articles(data_dir=str(output_dir))
    assert second["files_updated"] == 0


def test_fetch_and_save_articles_strict_deduplication(tmp_path):
    output_dir = tmp_path / "articles_lake"
    output_dir.mkdir()

    events = [
        {
            "id": 801,
            "datetime": "2026-10-17 08:15:00 +02:00",
            "name": "17 oktober 08.15, Trafikolycka, Linköping",
            "type": "Trafikolycka",
            "summary": "Olycka på E4",
            "url": "/aktuellt/handelser/2026/oktober/17/linkoping-olycka/",
            "location": {"name": "Östergötlands län", "gps": "58.4108,15.6214"}
        },
        # Duplicate with same ID in same payload
        {
            "id": 801,
            "datetime": "2026-10-17 08:15:00 +02:00",
            "name": "17 oktober 08.15, Trafikolycka, Linköping",
            "type": "Trafikolycka",
            "summary": "Olycka på E4",
            "url": "/aktuellt/handelser/2026/oktober/17/linkoping-olycka/",
            "location": {"name": "Östergötlands län", "gps": "58.4108,15.6214"}
        },
        # Another distinct event
        {
            "id": 802,
            "datetime": "2026-10-17 09:30:00 +02:00",
            "name": "17 oktober 09.30, Brand, Motala",
            "type": "Brand",
            "summary": "Bilbrand på Rv 34",
            "url": "/aktuellt/handelser/2026/oktober/17/motala-brand/",
            "location": {"name": "Östergötlands län", "gps": "58.5371,15.0365"}
        }
    ]

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.text = SAMPLE_TRAFFIC_ARTICLE_HTML

    with patch("requests.Session.get", return_value=mock_resp) as mock_get:
        # Run 1: Should fetch 2 distinct IDs (801 and 802) despite 3 events in list
        res = fetch_and_save_articles(events, output_dir=str(output_dir), only_categories=None)
        assert res["new_articles_saved"] == 2
        assert mock_get.call_count == 2

        # Run 2: Exact same events -> 0 new fetches, HTTP is NOT called
        res_second = fetch_and_save_articles(events, output_dir=str(output_dir), only_categories=None)
        assert res_second["new_articles_saved"] == 0
        assert res_second["already_cached_skipped"] == 3
        # Call count should not have increased
        assert mock_get.call_count == 2

    # Verify partition file contents
    saved_file = output_dir / "polisen_articles_2026_10.json"
    assert saved_file.exists()
    with open(saved_file, "r", encoding="utf-8") as f:
        data = json.load(f)
    assert len(data) == 2
    parent_ids = [d["parent_event_id"] for d in data]
    assert parent_ids == [802, 801]  # Sorted by datetime descending


def test_fetch_and_save_articles_string_and_int_id_handling(tmp_path):
    output_dir = tmp_path / "articles_types"
    output_dir.mkdir()
    filepath = output_dir / "polisen_articles_2026_10.json"

    # Pre-populate with string parent_event_id "901"
    existing = [{
        "parent_event_id": "901",
        "parent_event_name": "Pre-existing",
        "event_datetime": "2026-10-17 07:00:00 +02:00",
        "title": "Old Article"
    }]
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(existing, f)

    # Incoming has int 901 (duplicate) and new int 902
    events = [
        {"id": 901, "datetime": "2026-10-17 07:00:00 +02:00", "url": "/event/901/"},
        {"id": 902, "datetime": "2026-10-17 08:00:00 +02:00", "url": "/event/902/"}
    ]

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.text = SAMPLE_TRAFFIC_ARTICLE_HTML

    with patch("requests.Session.get", return_value=mock_resp) as mock_get:
        res = fetch_and_save_articles(events, output_dir=str(output_dir), only_categories=None)
        # Only 902 should be fetched because 901 was already cached
        assert res["new_articles_saved"] == 1
        assert mock_get.call_count == 1

    with open(filepath, "r", encoding="utf-8") as f:
        saved = json.load(f)
    assert len(saved) == 2


def test_fetch_and_save_articles_cross_month_deduplication(tmp_path):
    output_dir = tmp_path / "articles_cross_month"
    output_dir.mkdir()

    # Pre-populate September partition with article 1001
    sep_file = output_dir / "polisen_articles_2026_09.json"
    existing_sep = [{
        "parent_event_id": 1001,
        "parent_event_name": "September Crash",
        "event_datetime": "2026-09-30 23:55:00 +02:00",
        "title": "September Article"
    }]
    with open(sep_file, "w", encoding="utf-8") as f:
        json.dump(existing_sep, f)

    # Incoming events: 1001 re-sent with October date, and new event 1002
    events = [
        {"id": 1001, "datetime": "2026-10-01 00:05:00 +02:00", "url": "/event/1001/"},
        {"id": 1002, "datetime": "2026-10-01 01:10:00 +02:00", "url": "/event/1002/"}
    ]

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.text = SAMPLE_TRAFFIC_ARTICLE_HTML

    with patch("requests.Session.get", return_value=mock_resp) as mock_get:
        res = fetch_and_save_articles(events, output_dir=str(output_dir), only_categories=None)
        # 1001 is already cached in September, so only 1002 should be fetched
        assert res["new_articles_saved"] == 1
        assert res["already_cached_skipped"] == 1
        assert mock_get.call_count == 1

    oct_file = output_dir / "polisen_articles_2026_10.json"
    assert oct_file.exists()
    with open(oct_file, "r", encoding="utf-8") as f:
        oct_saved = json.load(f)
    assert len(oct_saved) == 1
    assert oct_saved[0]["parent_event_id"] == 1002

