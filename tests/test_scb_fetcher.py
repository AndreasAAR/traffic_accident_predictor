import os
import json
import pytest
from ingestion.scb_fetcher import fetch_population_data

@pytest.fixture
def mock_scb_response():
    return {
        "columns": [
            {"code": "Region", "text": "region", "type": "d"},
            {"code": "ContentsCode", "text": "Population", "type": "c"},
            {"code": "Tid", "text": "year", "type": "t"}
        ],
        "data": [
            {"key": ["01", "BE0101N1", "2023"], "values": ["2440027"]},
            {"key": ["03", "BE0101N1", "2023"], "values": ["393437"]}
        ]
    }

def test_fetch_population_data(mocker, mock_scb_response, tmp_path):
    mock_post = mocker.patch("requests.post")
    mock_post.return_value.status_code = 200
    mock_post.return_value.json.return_value = mock_scb_response

    output_dir = tmp_path / "data"
    output_dir.mkdir()
    
    saved_file = fetch_population_data(output_dir=str(output_dir))
    
    assert os.path.exists(saved_file)
    
    with open(saved_file, "r", encoding="utf-8") as f:
        data = json.load(f)
        
    assert len(data) == 2
    
    county_01 = next(item for item in data if item["county_code"] == "01")
    assert county_01["population"] == 2440027
    assert county_01["year"] == "2023"

def test_fetch_population_data_logs_success(mocker, mock_scb_response, tmp_path):
    mock_post = mocker.patch("requests.post")
    mock_post.return_value.status_code = 200
    mock_post.return_value.json.return_value = mock_scb_response
    log = mocker.patch("ingestion.scb_fetcher.log_fetch")

    saved_file = fetch_population_data(output_dir=str(tmp_path))

    kwargs = log.call_args.kwargs
    assert kwargs["source_name"] == "SCB Population"
    assert kwargs["status"] == "SUCCESS"
    assert kwargs["new_records_added"] == 2
    assert kwargs["file_modified"] == saved_file
