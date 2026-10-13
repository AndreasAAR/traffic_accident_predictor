import io
import pandas as pd
import pytest

from ingestion.historical_accidents_fetcher import fetch_historical_accidents


@pytest.fixture
def excel_bytes():
    df = pd.DataFrame([
        ["Trafikanalys Rapport", None, None],
        ["Län", "År", "Antal olyckor"],
        ["Stockholms län", 2023, 4200],
        ["Skåne län", 2023, 3500],
    ])
    buffer = io.BytesIO()
    df.to_excel(buffer, index=False, header=False)
    return buffer.getvalue()


def test_historical_accidents_fetch_is_logged(mocker, excel_bytes, tmp_path):
    get = mocker.patch("requests.get")
    get.return_value.status_code = 200
    get.return_value.content = excel_bytes
    log = mocker.patch("ingestion.historical_accidents_fetcher.log_fetch")

    excel_file, json_files = fetch_historical_accidents(output_dir=str(tmp_path))

    kwargs = log.call_args.kwargs
    assert kwargs["source_name"] == "Trafikanalys Accidents (Transportstyrelsen)"
    assert kwargs["status"] == "SUCCESS"
    assert kwargs["file_modified"] == excel_file
    assert kwargs["new_records_added"] == len(json_files)


def test_historical_accidents_failure_is_logged(mocker, tmp_path):
    get = mocker.patch("requests.get", side_effect=RuntimeError("network down"))
    log = mocker.patch("ingestion.historical_accidents_fetcher.log_fetch")

    with pytest.raises(RuntimeError):
        fetch_historical_accidents(output_dir=str(tmp_path))

    kwargs = log.call_args.kwargs
    assert kwargs["status"] == "FAILED"
    assert "network down" in kwargs["error_message"]
