import os
import json
import pytest
import pandas as pd
import io
from ingestion.historical_accidents_fetcher import fetch_historical_accidents

@pytest.fixture
def mock_excel_response():
    # Create a messy Excel dataframe
    # Header starts on row 3 (index 2)
    df = pd.DataFrame([
        ["Trafikanalys Rapport", None, None],
        ["Datum: 2023-01-01", None, None],
        ["Län", "År", "Antal olyckor"], # Row 2 is the actual header
        ["Stockholms län", "2023", 4200], # Sometimes has 'län' suffix
        ["Skåne län", "2023", 3500],
        ["Okänt län", "2023", 10], # Should be ignored
        ["Summa", "2023", 7710]    # Should be ignored
    ])
    
    excel_file = io.BytesIO()
    df.to_excel(excel_file, index=False, header=False)
    excel_file.seek(0)
    return excel_file.read()

def test_fetch_historical_accidents(mocker, mock_excel_response, tmp_path):
    mock_get = mocker.patch("requests.get")
    mock_get.return_value.status_code = 200
    mock_get.return_value.content = mock_excel_response
    
    output_dir = tmp_path / "data"
    output_dir.mkdir()
    
    excel_file, saved_files = fetch_historical_accidents(output_dir=str(output_dir))
    
    assert os.path.exists(excel_file)
    assert len(saved_files) == 1
    assert os.path.exists(saved_files[0])
    
    with open(saved_files[0], "r", encoding="utf-8") as f:
        data = json.load(f)
        
    assert len(data) == 2 # Only Stockholm and Skåne
    
    stockholm = next(item for item in data if "Stockholm" in item["Län"])
    assert stockholm["Antal olyckor"] == 4200
    
    skane = next(item for item in data if "Skåne" in item["Län"])
    assert skane["Antal olyckor"] == 3500
