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
