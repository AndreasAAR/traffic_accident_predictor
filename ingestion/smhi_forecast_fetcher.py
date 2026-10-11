import os
import sys
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
import json
import datetime
import requests
from ingestion.db_logger import log_fetch

# SMHI snow1g API requires max 6 decimal precision
SMHI_FORECAST_URL = "https://opendata-download-metfcst.smhi.se/api/category/snow1g/version/1/geotype/point/lon/{lon}/lat/{lat}/data.json"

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

def fetch_forecasts(output_dir="data/smhi/forecasts"):
    """
    Fetches the 10-day meteorological forecast (MetFcst) for the 21 Swedish counties.
    Saves the data into a daily partitioned JSON file.
    """
    os.makedirs(output_dir, exist_ok=True)
    today_str = datetime.datetime.now().strftime("%Y_%m_%d")
    filepath = os.path.join(output_dir, f"forecasts_{today_str}.json")
    
    forecasts = {}
    total_fetched = 0
    
    try:
        for county, coords in COUNTY_COORDINATES.items():
            lon = round(coords["lon"], 4)
            lat = round(coords["lat"], 4)
            url = SMHI_FORECAST_URL.format(lon=lon, lat=lat)
            
            print(f"Fetching forecast for {county}...")
            response = requests.get(url, timeout=10)
            
            if response.status_code == 200:
                forecasts[county] = response.json()
                total_fetched += 1
            else:
                print(f"Failed to fetch {county}: HTTP {response.status_code}")
                
        # We always overwrite the current day's file if run multiple times a day
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(forecasts, f, ensure_ascii=False, indent=2)
            
        print(f"Saved {total_fetched} regional forecasts to {filepath}")
        
        log_fetch(
            source_name="SMHI MetFcst",
            status="SUCCESS",
            new_records_added=total_fetched,
            file_modified=filepath
        )
    except Exception as e:
        print(f"Failed to fetch SMHI Forecasts: {e}")
        log_fetch(
            source_name="SMHI MetFcst",
            status="FAILED",
            new_records_added=0,
            error_message=str(e)
        )
        raise e

if __name__ == "__main__":
    fetch_forecasts()
