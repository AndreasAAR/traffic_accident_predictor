import os
import sys
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
import json
import datetime
import requests
import math
import gzip
from ingestion.db_logger import log_fetch
from ingestion.smhi_forecast_fetcher import COUNTY_COORDINATES

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DEFAULT_OUTPUT_DIR = os.path.join(REPO_ROOT, "data", "smhi", "observations")

# Parameter 1 is Air Temperature (momentary)
METOBS_STATIONS_URL = "https://opendata-download-metobs.smhi.se/api/version/1.0/parameter/1.json"
# We fetch 'latest-months' to ensure we have recent historical data for backfilling,
# and new delta data for today.
METOBS_DATA_URL = "https://opendata-download-metobs.smhi.se/api/version/1.0/parameter/1/station/{station_id}/period/latest-months/data.json"

def haversine_dist(lat1, lon1, lat2, lon2):
    """Calculates the great-circle distance between two points on the Earth."""
    R = 6371.0 # km
    dLat = math.radians(lat2 - lat1)
    dLon = math.radians(lon2 - lon1)
    a = math.sin(dLat / 2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dLon / 2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c

def find_closest_active_stations(stations_data):
    """Matches each county coordinate to the closest physically active weather station."""
    active_stations = [s for s in stations_data if s.get('active', False)]
    closest_stations = {}
    
    for county, coords in COUNTY_COORDINATES.items():
        min_dist = float('inf')
        best_station = None
        for s in active_stations:
            dist = haversine_dist(coords['lat'], coords['lon'], s['latitude'], s['longitude'])
            if dist < min_dist:
                min_dist = dist
                best_station = s
        closest_stations[county] = best_station
    return closest_stations

def fetch_observations(output_dir=DEFAULT_OUTPUT_DIR):
    """
    Fetches real-time and recent historical weather observations from physical SMHI stations.
    Automatically assigns the closest active station to our regional centroids.
    Saves as gzip-compressed JSON (.json.gz) to keep storage footprint moderate.
    """
    os.makedirs(output_dir, exist_ok=True)
    today_str = datetime.datetime.now().strftime("%Y_%m_%d")
    filepath = os.path.join(output_dir, f"obs_temp_{today_str}.json.gz")
    
    try:
        # 1. Get all stations for Temp (Param 1)
        print(f"Fetching station list from {METOBS_STATIONS_URL}...")
        resp = requests.get(METOBS_STATIONS_URL, timeout=10)
        resp.raise_for_status()
        stations = resp.json().get("station", [])
        
        # 2. Find closest stations for our 21 regions
        closest = find_closest_active_stations(stations)
        
        # 3. Fetch data for these 21 stations
        observations = {}
        total_fetched = 0
        
        for county, station in closest.items():
            s_id = station['key']
            print(f"Fetching observations for {county} (Station: {station['name']} - {s_id})...")
            url = METOBS_DATA_URL.format(station_id=s_id)
            
            data_resp = requests.get(url, timeout=10)
            if data_resp.status_code == 200:
                observations[county] = {
                    "station_id": s_id,
                    "station_name": station['name'],
                    "distance_km": round(haversine_dist(COUNTY_COORDINATES[county]['lat'], COUNTY_COORDINATES[county]['lon'], station['latitude'], station['longitude']), 2),
                    "data": data_resp.json()
                }
                total_fetched += 1
            else:
                print(f"Failed for {county}: {data_resp.status_code}")
                
        # Overwrite the daily snapshot with gzip compression
        with gzip.open(filepath, "wt", encoding="utf-8") as f:
            json.dump(observations, f, ensure_ascii=False)
            
        print(f"Saved {total_fetched} regional observations to {filepath}")
        
        log_fetch(
            source_name="SMHI MetObs",
            status="SUCCESS",
            new_records_added=total_fetched,
            file_modified=filepath
        )
    except Exception as e:
        print(f"Failed to fetch SMHI Observations: {e}")
        log_fetch(
            source_name="SMHI MetObs",
            status="FAILED",
            new_records_added=0,
            error_message=str(e)
        )
        raise e

if __name__ == "__main__":
    fetch_observations()
