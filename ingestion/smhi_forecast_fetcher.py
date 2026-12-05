import os
import sys
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
import gzip
import glob
import json
import time
import datetime
import requests
from ingestion.db_logger import log_fetch

# SMHI snow1g API requires max 6 decimal precision
SMHI_FORECAST_URL = "https://opendata-download-metfcst.smhi.se/api/category/snow1g/version/1/geotype/point/lon/{lon}/lat/{lat}/data.json"

SOURCE_NAME = "SMHI MetFcst"
REQUEST_RETRIES = 2          # extra attempts after the first one
RETRY_BACKOFF_SECONDS = 2

# Static list of the 21 Swedish county capitals as representative points for the counties.
# In a highly granular model, we would use all 290 kommuner (municipalities), 
# but this is sufficient for regional risk modeling.
COUNTY_COORDINATES = {
    "Stockholm": {"lat": 59.3293, "lon": 18.0686},
    "Uppsala": {"lat": 59.8586, "lon": 17.6389},
    "Södermanland": {"lat": 58.7530, "lon": 17.0093}, # Nyköping
    "Östergötland": {"lat": 58.4108, "lon": 15.6214}, # Linköping
    "Jönköping": {"lat": 57.7815, "lon": 14.1562},
    "Kronoberg": {"lat": 56.8777, "lon": 14.8091}, # Växjö
    "Kalmar": {"lat": 56.6616, "lon": 16.3616},
    "Gotland": {"lat": 57.6348, "lon": 18.2948}, # Visby
    "Blekinge": {"lat": 56.1612, "lon": 15.5869}, # Karlskrona
    "Skåne": {"lat": 55.6049, "lon": 13.0038}, # Malmö
    "Halland": {"lat": 56.6745, "lon": 12.8578}, # Halmstad
    "Västra Götaland": {"lat": 57.7089, "lon": 11.9746}, # Göteborg
    "Värmland": {"lat": 59.4022, "lon": 13.5115}, # Karlstad
    "Örebro": {"lat": 59.2741, "lon": 15.2066},
    "Västmanland": {"lat": 59.6111, "lon": 16.5464}, # Västerås
    "Dalarna": {"lat": 60.6044, "lon": 15.6253}, # Falun
    "Gävleborg": {"lat": 60.6745, "lon": 17.1417}, # Gävle
    "Västernorrland": {"lat": 62.6323, "lon": 17.9379}, # Härnösand
    "Jämtland": {"lat": 63.1767, "lon": 14.6361}, # Östersund
    "Västerbotten": {"lat": 63.8258, "lon": 20.2630}, # Umeå
    "Norrbotten": {"lat": 65.5848, "lon": 22.1567} # Luleå
}


def _get_with_retry(url):
    """GET with a short retry for network errors and 5xx responses. Returns the response, or None."""
    response = None
    for attempt in range(REQUEST_RETRIES + 1):
        try:
            response = requests.get(url, timeout=10)
            if response.status_code == 200:
                return response
            if response.status_code < 500:
                return None  # a client error will not fix itself on retry
        except requests.RequestException as e:
            print(f"Request error ({e}), attempt {attempt + 1}")
            response = None
        if attempt < REQUEST_RETRIES:
            time.sleep(RETRY_BACKOFF_SECONDS * (attempt + 1))
    return None


def _latest_saved_reference_time(output_dir):
    """Model run time (referenceTime) of the newest saved snapshot, or None."""
    snapshots = sorted(glob.glob(os.path.join(output_dir, "forecasts_*.json.gz")))
    if not snapshots:
        return None
    try:
        with gzip.open(snapshots[-1], "rt", encoding="utf-8") as f:
            return json.load(f).get("reference_time")
    except (OSError, ValueError):
        return None


REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DEFAULT_OUTPUT_DIR = os.path.join(REPO_ROOT, "data", "smhi", "forecasts")

def fetch_forecasts(output_dir=DEFAULT_OUTPUT_DIR, now=None):
    """
    Fetches the 10-day meteorological forecast (MetFcst) for the 21 Swedish counties and
    saves it as a timestamped, gzip-compressed snapshot (``forecasts_<UTC time>.json.gz``).

    Snapshots are never overwritten: the archive of past forecasts is what lets the model
    train on forecasts as they were issued (see specs/analysis_design.md, Protocol 3).
    SMHI cannot be backfilled, so a missed run is a permanent gap.

    If SMHI's model run (referenceTime) is unchanged since the last saved snapshot, nothing is
    written and None is returned. Otherwise returns the path of the new snapshot.
    """
    os.makedirs(output_dir, exist_ok=True)
    now = now or datetime.datetime.now(datetime.timezone.utc)

    forecasts = {}
    missing = []

    try:
        for county, coords in COUNTY_COORDINATES.items():
            lon = round(coords["lon"], 4)
            lat = round(coords["lat"], 4)
            url = SMHI_FORECAST_URL.format(lon=lon, lat=lat)

            print(f"Fetching forecast for {county}...")
            response = _get_with_retry(url)
            if response is None:
                print(f"Failed to fetch {county}")
                missing.append(county)
            else:
                forecasts[county] = response.json()

        if not forecasts:
            raise RuntimeError("SMHI forecast fetch failed for every county")

        reference_time = max(f.get("referenceTime", "") for f in forecasts.values())

        if reference_time == _latest_saved_reference_time(output_dir):
            print(f"SMHI model run {reference_time} already saved; nothing new.")
            log_fetch(
                source_name=SOURCE_NAME,
                status="SUCCESS" if not missing else "PARTIAL",
                new_records_added=0,
                error_message=None if not missing else f"Missing counties: {', '.join(missing)}",
            )
            return None

        filepath = os.path.join(output_dir, f"forecasts_{now.strftime('%Y%m%dT%H%M%SZ')}.json.gz")
        snapshot = {
            "fetched_at": now.isoformat(),
            "reference_time": reference_time,
            "source_url_template": SMHI_FORECAST_URL,
            "forecasts": forecasts,
        }
        with gzip.open(filepath, "wt", encoding="utf-8") as f:
            json.dump(snapshot, f, ensure_ascii=False, separators=(",", ":"))

        print(f"Saved {len(forecasts)} regional forecasts to {filepath}")

        log_fetch(
            source_name=SOURCE_NAME,
            status="SUCCESS" if not missing else "PARTIAL",
            new_records_added=len(forecasts),
            file_modified=filepath,
            error_message=None if not missing else f"Missing counties: {', '.join(missing)}",
        )
        return filepath
    except Exception as e:
        print(f"Failed to fetch SMHI Forecasts: {e}")
        log_fetch(
            source_name=SOURCE_NAME,
            status="FAILED",
            new_records_added=0,
            error_message=str(e)
        )
        raise e

if __name__ == "__main__":
    fetch_forecasts()
