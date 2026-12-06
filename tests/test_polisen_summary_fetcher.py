import pytest
import os
import json
from unittest.mock import patch, MagicMock
from ingestion.polisen_summary_fetcher import (
    extract_article_payload,
    process_summary_events,
)

SAMPLE_SUMMARY_HTML = """
<!DOCTYPE html>
<html>
<head><title>17 oktober 07.52, Sammanfattning natt, Södermanlands län | Polisen</title></head>
<body>
    <div class="event-page editorial-content">
        <h1>17 oktober 07.52, Sammanfattning natt, Södermanlands län</h1>
        <p class="preamble">Här följer en sammanfattning av nattens händelser.</p>
        <div class="event-content">
            <div class="text-body editorial-html">
                <p>Polisens regionledningscentral har mellan klockan 22.00-07.00 hanterat ett 90-tal ärenden som rör Södermanlands län. Sex viltolyckor har inträffat (vildsvin, hjort, rådjur) i de flesta fall utan personskador. En mindre trafikolycka skedde dock i Malmköping 23.20 efter att föraren väjt för ett vildsvin. Föraren upplevde smärta i buken och fick åka ambulans från platsen.</p>
                <p><strong>04.28 Rattfylleri – Nyköping</strong></p>
                <p>Strax innan Nyköping slutar färden i en singelolycka som delvis blockerar vägen.</p>
            </div>
            <div class="page-meta-data">
                <dl>
                    <dt>Text av</dt>
                    <dd>Presstalesperson Johanna Malm</dd>
                    <dt>Publicerad</dt>
                    <dd><time datetime="2026-10-17T07:54:40">17 oktober 2026 07.54</time></dd>
                </dl>
            </div>
        </div>
    </div>
</body>
</html>
"""

def test_extract_article_payload():
    payload = extract_article_payload(SAMPLE_SUMMARY_HTML)
    assert payload is not None
    assert payload["title"] == "17 oktober 07.52, Sammanfattning natt, Södermanlands län"
    assert payload["author"] == "Presstalesperson Johanna Malm"
    assert payload["published_datetime"] == "2026-10-17T07:54:40"
    assert payload["has_traffic_incident"] is True
    assert "En mindre trafikolycka skedde dock i Malmköping" in payload["body_text"]
    assert "singelolycka" in payload["body_text"]
    assert payload["viltolyckor_mentioned"] == 6

def test_process_summary_events_idempotent(tmp_path):
    output_dir = tmp_path / "polisen"
    output_dir.mkdir()
    
    events = [
        {
            "id": 656528,
            "datetime": "2026-10-17 7:54:40 +02:00",
            "name": "17 oktober 07.52, Sammanfattning natt, Södermanlands län",
            "type": "Sammanfattning natt",
            "summary": "Här följer en sammanfattning av nattens händelser.",
            "url": "/aktuellt/handelser/2026/oktober/17/17-oktober-07.52-sammanfattning-natt-sodermanlands-lan/",
            "location": {"name": "Södermanlands län", "gps": "59.033635,16.75189"}
        },
        {
            "id": 656524,
            "datetime": "2026-10-17 7:42:20 +02:00",
            "name": "17 oktober 04.33, Brand, Göteborg",
            "type": "Brand",
            "summary": "Det brinner i en mataffär.",
            "url": "/aktuellt/handelser/2026/oktober/17/17-oktober-04.33-brand-goteborg/",
            "location": {"name": "Västra Götalands län", "gps": "58.252793,13.059643"}
        }
    ]
    
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.text = SAMPLE_SUMMARY_HTML

    with patch("requests.Session.get", return_value=mock_resp):
        res = process_summary_events(events, output_dir=str(output_dir))
        assert res["new_summaries_saved"] == 1

        # Second run should skip and add 0 (idempotent deduplication)
        res_second = process_summary_events(events, output_dir=str(output_dir))
        assert res_second["new_summaries_saved"] == 0

    # Verify JSON structure
    saved_file = output_dir / "polisen_articles_2026_10.json"
    assert saved_file.exists()
    with open(saved_file, "r", encoding="utf-8") as f:
        data = json.load(f)
    assert len(data) == 1
    assert data[0]["parent_event_id"] == 656528
    assert data[0]["parent_event_name"] == "17 oktober 07.52, Sammanfattning natt, Södermanlands län"
    assert data[0]["event_date"] == "2026-10-17"
