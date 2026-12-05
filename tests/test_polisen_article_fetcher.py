import os
import json
import pytest
from unittest.mock import patch, MagicMock
from ingestion.polisen_article_fetcher import (
    extract_article_payload,
    fetch_and_save_articles,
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

