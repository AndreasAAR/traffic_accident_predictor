import os
import json
import pytest
from ingestion.polisen_fetcher import fetch_and_save_events

@pytest.fixture
def mock_polisen_response():
    return [
        {
            "id": 101,
            "datetime": "2023-10-06 14:00:00 +02:00",
            "name": "06 oktober 14:00, Trafikolycka, Stockholm",
            "summary": "Trafikolycka på E4...",
            "url": "https://polisen.se/...1",
            "type": "Trafikolycka",
            "location": {
                "name": "Stockholm",
                "gps": "59.3293,18.0686"
            }
        },
        {
            "id": 102,
            "datetime": "2023-10-06 14:15:00 +02:00",
            "name": "06 oktober 14:15, Trafikhinder, Göteborg",
            "summary": "Trafikhinder på E6...",
            "url": "https://polisen.se/...2",
            "type": "Trafikhinder",
            "location": {
                "name": "Göteborg",
                "gps": "57.7088,11.9745"
            }
        },
        # Duplicate to test deduplication
        {
            "id": 101,
            "datetime": "2023-10-06 14:00:00 +02:00",
            "name": "06 oktober 14:00, Trafikolycka, Stockholm",
            "summary": "Trafikolycka på E4...",
            "url": "https://polisen.se/...1",
            "type": "Trafikolycka",
            "location": {
                "name": "Stockholm",
                "gps": "59.3293,18.0686"
            }
        }
    ]

def test_fetch_and_save_events(mocker, mock_polisen_response, tmp_path):
    # Mock requests.get
    mock_get = mocker.patch("requests.get")
    mock_get.return_value.status_code = 200
    mock_get.return_value.json.return_value = mock_polisen_response

    output_dir = tmp_path / "data"
    output_dir.mkdir()
    
    # Run the fetcher
    saved_file = fetch_and_save_events(output_dir=str(output_dir))
    
    # Verify file was created
    assert os.path.exists(saved_file)
    
    # Verify contents
    with open(saved_file, "r", encoding="utf-8") as f:
        data = json.load(f)
        
    # Should deduplicate to 2 events
    assert len(data) == 2
    
    # Verify extracted fields
    ids = [item["id"] for item in data]
    assert 101 in ids
    assert 102 in ids
    
    # Check that required fields are extracted
    item_101 = next(item for item in data if item["id"] == 101)
    assert item_101["type"] == "Trafikolycka"
    assert item_101["datetime"] == "2023-10-06 14:00:00 +02:00"
    assert item_101["location"]["name"] == "Stockholm"
    assert item_101["location"]["gps"] == "59.3293,18.0686"


def test_polisen_idempotency_and_no_duplicates(mocker, mock_polisen_response, tmp_path):
    mock_get = mocker.patch("requests.get")
    mock_get.return_value.status_code = 200
    mock_get.return_value.json.return_value = mock_polisen_response

    output_dir = tmp_path / "data_idempotent"
    output_dir.mkdir()

    # First fetch: should save 2 distinct events (101 and 102)
    saved_file = fetch_and_save_events(output_dir=str(output_dir))
    with open(saved_file, "r", encoding="utf-8") as f:
        first_run_data = json.load(f)
    assert len(first_run_data) == 2

    # Second fetch with identical payload: should add 0 duplicates
    fetch_and_save_events(output_dir=str(output_dir))
    with open(saved_file, "r", encoding="utf-8") as f:
        second_run_data = json.load(f)
    assert len(second_run_data) == 2
    assert [x["id"] for x in second_run_data] == [102, 101]


def test_polisen_string_and_int_id_deduplication(mocker, tmp_path):
    output_dir = tmp_path / "data_types"
    output_dir.mkdir()
    filepath = output_dir / "polisen_events_2026_10.json"

    # Pre-populate partition with string ID "301"
    existing = [
        {
            "id": "301",
            "datetime": "2026-10-01 10:00:00 +02:00",
            "name": "01 oktober 10:00, Trafikolycka, Uppsala",
            "summary": "Existing accident",
            "url": "https://polisen.se/...301",
            "type": "Trafikolycka",
            "location": {"name": "Uppsala", "gps": "59.8586,17.6389"}
        }
    ]
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(existing, f)

    # Incoming response has integer 301 (duplicate) and new integer 302
    incoming = [
        {
            "id": 301,
            "datetime": "2026-10-01 10:00:00 +02:00",
            "name": "01 oktober 10:00, Trafikolycka, Uppsala",
            "summary": "Existing accident duplicate",
            "url": "https://polisen.se/...301",
            "type": "Trafikolycka",
            "location": {"name": "Uppsala", "gps": "59.8586,17.6389"}
        },
        {
            "id": 302,
            "datetime": "2026-10-02 12:00:00 +02:00",
            "name": "02 oktober 12:00, Trafikhinder, Enköping",
            "summary": "New hazard",
            "url": "https://polisen.se/...302",
            "type": "Trafikhinder",
            "location": {"name": "Uppsala", "gps": "59.6358,17.0778"}
        }
    ]

    mock_get = mocker.patch("requests.get")
    mock_get.return_value.status_code = 200
    mock_get.return_value.json.return_value = incoming

    fetch_and_save_events(output_dir=str(output_dir))

    with open(filepath, "r", encoding="utf-8") as f:
        result = json.load(f)

    # Must contain exactly 2 events (301 and 302), no duplicate for 301
    assert len(result) == 2
    ids = [x["id"] for x in result]
    assert 301 in ids or "301" in ids
    assert 302 in ids


def test_polisen_cross_month_deduplication(mocker, tmp_path):
    output_dir = tmp_path / "data_cross_month"
    output_dir.mkdir()

    # Pre-populate September partition with event 401
    sep_file = output_dir / "polisen_events_2026_09.json"
    sep_events = [
        {
            "id": 401,
            "datetime": "2026-09-30 23:55:00 +02:00",
            "name": "30 september 23:55, Trafikolycka, Malmö",
            "summary": "Late September crash",
            "url": "https://polisen.se/...401",
            "type": "Trafikolycka",
            "location": {"name": "Skåne län", "gps": "55.6049,13.0038"}
        }
    ]
    with open(sep_file, "w", encoding="utf-8") as f:
        json.dump(sep_events, f)

    # Incoming response has event 401 (re-sent on boundary) and new event 402 in October
    incoming = [
        {
            "id": 401,
            "datetime": "2026-10-01 00:05:00 +02:00",
            "name": "01 oktober 00:05, Trafikolycka, Malmö",
            "summary": "Late September crash boundary duplicate",
            "url": "https://polisen.se/...401",
            "type": "Trafikolycka",
            "location": {"name": "Skåne län", "gps": "55.6049,13.0038"}
        },
        {
            "id": 402,
            "datetime": "2026-10-01 01:15:00 +02:00",
            "name": "01 oktober 01:15, Trafikhinder, Lund",
            "summary": "October hazard",
            "url": "https://polisen.se/...402",
            "type": "Trafikhinder",
            "location": {"name": "Skåne län", "gps": "55.7047,13.1910"}
        }
    ]

    mock_get = mocker.patch("requests.get")
    mock_get.return_value.status_code = 200
    mock_get.return_value.json.return_value = incoming

    fetch_and_save_events(output_dir=str(output_dir))

    # Verify October partition was created and contains ONLY event 402
    oct_file = output_dir / "polisen_events_2026_10.json"
    assert oct_file.exists()
    with open(oct_file, "r", encoding="utf-8") as f:
        oct_data = json.load(f)
    assert len(oct_data) == 1
    assert oct_data[0]["id"] == 402

    # Verify September partition still has event 401 and was untouched
    with open(sep_file, "r", encoding="utf-8") as f:
        sep_data = json.load(f)
    assert len(sep_data) == 1
    assert sep_data[0]["id"] == 401

