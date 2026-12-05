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


def test_process_monthly_strada_dataset(tmp_path):
    from ingestion.historical_accidents_fetcher import process_monthly_strada_dataset
    
    # Create sample raw json simulating Lan_Manad_PplusS
    sample_json = [
        {
            "Sammanvägd skadegrad_Län": "Stockholms län",
            "Allvarligt skadad (ISS 9-)_År": 2024,
            "Allvarligt skadad (ISS 9-)_1.0": 10.0,
            "Måttligt skadad (ISS 4-8)_1.0": 20.0,
            "Lindrigt skadad (ISS 1-3)_1.0": 100.0,
        }
    ]
    json_path = str(tmp_path / "Lan_Manad_PplusS_2024.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(sample_json, f)
        
    out_parquet = str(tmp_path / "strada_monthly.parquet")
    out_baseline = str(tmp_path / "baseline.csv")
    
    df = process_monthly_strada_dataset(
        input_file_or_dir=json_path,
        output_parquet=out_parquet,
        output_baseline_csv=out_baseline,
    )
    assert not df.empty
    assert os.path.exists(out_parquet)
    assert os.path.exists(out_baseline)
    assert "total_casualties" in df.columns
    stockholm_row = df[(df["county_code"] == 1) & (df["month"] == 1)]
    assert not stockholm_row.empty
    assert stockholm_row.iloc[0]["total_casualties"] == 130.0
