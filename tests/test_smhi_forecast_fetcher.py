import gzip
import json
import datetime
import pytest

from ingestion import smhi_forecast_fetcher as fetcher

UTC = datetime.timezone.utc
NOW = datetime.datetime(2026, 10, 13, 12, 0, tzinfo=UTC)
LATER = NOW + datetime.timedelta(hours=3)


def forecast_payload(reference_time="2026-10-13T11:15:00Z"):
    return {
        "createdTime": "2026-10-13T11:31:00Z",
        "referenceTime": reference_time,
        "geometry": {"type": "Point", "coordinates": [18.0, 59.3]},
        "timeSeries": [{"time": "2026-10-13T12:00:00Z", "data": {"air_temperature": 4.2}}],
    }


class FakeResponse:
    def __init__(self, status_code=200, payload=None):
        self.status_code = status_code
        self._payload = payload

    def json(self):
        return self._payload


@pytest.fixture(autouse=True)
def no_sleep_and_no_db(mocker):
    mocker.patch("ingestion.smhi_forecast_fetcher.time.sleep")
    return mocker.patch("ingestion.smhi_forecast_fetcher.log_fetch")


def read_snapshot(path):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return json.load(f)


def test_saves_a_timestamped_compressed_snapshot_with_lineage(mocker, tmp_path):
    mocker.patch("requests.get", return_value=FakeResponse(200, forecast_payload()))

    path = fetcher.fetch_forecasts(output_dir=str(tmp_path), now=NOW)

    assert path.endswith("forecasts_20261013T120000Z.json.gz")
    snapshot = read_snapshot(path)
    assert snapshot["fetched_at"] == "2026-10-13T12:00:00+00:00"
    assert snapshot["reference_time"] == "2026-10-13T11:15:00Z"
    assert "snow1g" in snapshot["source_url_template"]
    assert set(snapshot["forecasts"]) == set(fetcher.COUNTY_COORDINATES)


def test_unchanged_model_run_is_not_saved_again(mocker, tmp_path, no_sleep_and_no_db):
    mocker.patch("requests.get", return_value=FakeResponse(200, forecast_payload()))

    first = fetcher.fetch_forecasts(output_dir=str(tmp_path), now=NOW)
    second = fetcher.fetch_forecasts(output_dir=str(tmp_path), now=LATER)

    assert first is not None
    assert second is None
    assert len(list(tmp_path.glob("*.json.gz"))) == 1
    last_call = no_sleep_and_no_db.call_args_list[-1].kwargs
    assert last_call["status"] == "SUCCESS"
    assert last_call["new_records_added"] == 0


def test_new_model_run_is_saved_as_a_second_snapshot(mocker, tmp_path):
    get = mocker.patch("requests.get", return_value=FakeResponse(200, forecast_payload("2026-10-13T11:15:00Z")))
    fetcher.fetch_forecasts(output_dir=str(tmp_path), now=NOW)

    get.return_value = FakeResponse(200, forecast_payload("2026-10-13T14:15:00Z"))
    second = fetcher.fetch_forecasts(output_dir=str(tmp_path), now=LATER)

    assert second is not None
    assert len(list(tmp_path.glob("*.json.gz"))) == 2


def test_transient_server_error_is_retried(mocker, tmp_path):
    responses = [FakeResponse(503)] + [FakeResponse(200, forecast_payload())] * 100
    mocker.patch("requests.get", side_effect=responses)

    path = fetcher.fetch_forecasts(output_dir=str(tmp_path), now=NOW)

    assert set(read_snapshot(path)["forecasts"]) == set(fetcher.COUNTY_COORDINATES)


def test_missing_counties_log_partial_not_success(mocker, tmp_path, no_sleep_and_no_db):
    def fake_get(url, timeout=10):
        if "lat/59.3293" in url:  # Stockholm always fails
            return FakeResponse(500)
        return FakeResponse(200, forecast_payload())

    mocker.patch("requests.get", side_effect=fake_get)

    path = fetcher.fetch_forecasts(output_dir=str(tmp_path), now=NOW)

    assert "Stockholm" not in read_snapshot(path)["forecasts"]
    logged = no_sleep_and_no_db.call_args_list[-1].kwargs
    assert logged["status"] == "PARTIAL"
    assert "Stockholm" in logged["error_message"]


def test_total_failure_logs_failed_and_saves_nothing(mocker, tmp_path, no_sleep_and_no_db):
    mocker.patch("requests.get", return_value=FakeResponse(500))

    with pytest.raises(RuntimeError):
        fetcher.fetch_forecasts(output_dir=str(tmp_path), now=NOW)

    assert list(tmp_path.glob("*.json.gz")) == []
    assert no_sleep_and_no_db.call_args_list[-1].kwargs["status"] == "FAILED"
