import os
import sys
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
import json
import requests
from ingestion.db_logger import log_fetch

# SCB / Trafikanalys Table: Personbilar i trafik (PersBilarA) & Multi-Class Fordon i trafik (FordonTrafik)
SCB_VEHICLES_API_URL = "https://api.scb.se/OV0104/v1/doris/sv/ssd/TK/TK1001/TK1001A/PersBilarA"
SCB_FLEET_MIX_API_URL = "https://api.scb.se/OV0104/v1/doris/sv/ssd/TK/TK1001/TK1001A/FordonTrafik"

COUNTY_CODE_TO_NAME = {
    "01": "Stockholm",
    "03": "Uppsala",
    "04": "Södermanland",
    "05": "Östergötland",
    "06": "Jönköping",
    "07": "Kronoberg",
    "08": "Kalmar",
    "09": "Gotland",
    "10": "Blekinge",
    "12": "Skåne",
    "13": "Halland",
    "14": "Västra Götaland",
    "17": "Värmland",
    "18": "Örebro",
    "19": "Västmanland",
    "20": "Dalarna",
    "21": "Gävleborg",
    "22": "Västernorrland",
    "23": "Jämtland",
    "24": "Västerbotten",
    "25": "Norrbotten"
}

def fetch_vehicle_data(output_dir="data/trafikanalys"):
    """
    Fetches the latest registered passenger vehicle counts (personbilar i trafik)
    by county from Statistics Sweden / Trafikanalys.
    """
    os.makedirs(output_dir, exist_ok=True)
    filepath = os.path.join(output_dir, "scb_vehicles_by_county.json")
    
    query = {
        "query": [
            {
                "code": "Region",
                "selection": {
                    "filter": "all",
                    "values": ["*"]
                }
            },
            {
                "code": "Agarkategori",
                "selection": {
                    "filter": "item",
                    "values": ["000"]  # 000 = totalt
                }
            },
            {
                "code": "ContentsCode",
                "selection": {
                    "filter": "item",
                    "values": ["TK1001AB"]  # Antal
                }
            },
            {
                "code": "Tid",
                "selection": {
                    "filter": "top",
                    "values": ["1"]  # Latest available year
                }
            }
        ],
        "response": {
            "format": "json"
        }
    }

    try:
        response = requests.post(SCB_VEHICLES_API_URL, json=query, timeout=15)
        response.raise_for_status()
        
        response_data = response.json()
        parsed_data = []

        for item in response_data.get("data", []):
            keys = item.get("key", [])
            values = item.get("values", [])
            
            # Key 0 is Region, Key 1 is Agarkategori ('000'), Key 2 is Year
            if len(keys) >= 3 and len(values) >= 1:
                region_code = keys[0]
                year = keys[2]
                
                # Filter strictly for the 21 active Swedish counties
                if region_code in COUNTY_CODE_TO_NAME:
                    county_name = COUNTY_CODE_TO_NAME[region_code]
                    try:
                        vehicles_count = int(values[0])
                    except (ValueError, TypeError):
                        vehicles_count = 0

                    parsed_data.append({
                        "county_code": region_code,
                        "county_name": county_name,
                        "registered_passenger_cars": vehicles_count,
                        "year": year
                    })

        # Sort by county code
        parsed_data = sorted(parsed_data, key=lambda x: x["county_code"])

        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(parsed_data, f, ensure_ascii=False, indent=2)

        print(f"Successfully fetched vehicle data for {len(parsed_data)} counties. Saved to {filepath}.")

        log_fetch(
            source_name="Trafikanalys Vehicles (SCB)",
            status="SUCCESS",
            new_records_added=len(parsed_data),
            file_modified=filepath
        )
        return filepath

    except Exception as e:
        print(f"Failed to fetch vehicle data: {e}")
        log_fetch(
            source_name="Trafikanalys Vehicles (SCB)",
            status="FAILED",
            new_records_added=0,
            error_message=str(e)
        )
        raise

def fetch_fleet_mix_data(output_dir="data/trafikanalys"):
    """
    Fetches multi-class active vehicle fleet counts by county from Statistics Sweden / Trafikanalys
    (FordonTrafik): passenger cars, light trucks, heavy trucks, buses, motorcycles/mopeds, and tractors.
    """
    os.makedirs(output_dir, exist_ok=True)
    filepath = os.path.join(output_dir, "scb_fleet_mix_by_county.json")

    query = {
        "query": [
            {
                "code": "Region",
                "selection": {
                    "filter": "item",
                    "values": sorted(COUNTY_CODE_TO_NAME.keys()),
                },
            },
            {
                "code": "Fordonsslag",
                "selection": {
                    "filter": "item",
                    "values": ["10", "20", "21", "22", "30", "40", "50", "60"],
                },
            },
            {
                "code": "ContentsCode",
                "selection": {
                    "filter": "item",
                    "values": ["TK1001AC"],
                },
            },
            {
                "code": "Tid",
                "selection": {
                    "filter": "top",
                    "values": ["1"],
                },
            },
        ],
        "response": {
            "format": "json",
        },
    }

    try:
        response = requests.post(SCB_FLEET_MIX_API_URL, json=query, timeout=15)
        response.raise_for_status()
        response_data = response.json()

        by_county = {}
        for c_code, c_name in COUNTY_CODE_TO_NAME.items():
            by_county[c_code] = {
                "county_code": c_code,
                "county_name": c_name,
                "passenger_cars": 0,
                "light_trucks": 0,
                "heavy_trucks": 0,
                "buses": 0,
                "motorcycles_mopeds": 0,
                "tractors": 0,
                "total_active_vehicles": 0,
                "year": "",
            }

        for item in response_data.get("data", []):
            keys = item.get("key", [])
            values = item.get("values", [])
            if len(keys) < 3 or not values:
                continue
            region_code, v_class, year = keys[0], keys[1], keys[-1]
            if region_code not in by_county:
                continue
            try:
                cnt = int(values[0])
            except (ValueError, TypeError):
                cnt = 0

            row = by_county[region_code]
            row["year"] = year
            if v_class == "10":
                row["passenger_cars"] += cnt
            elif v_class == "20":
                row["light_trucks"] += cnt
            elif v_class in ("21", "22"):
                row["heavy_trucks"] += cnt
            elif v_class == "30":
                row["buses"] += cnt
            elif v_class in ("40", "50"):
                row["motorcycles_mopeds"] += cnt
            elif v_class == "60":
                row["tractors"] += cnt

        parsed_data = []
        for c_code in sorted(by_county.keys()):
            row = by_county[c_code]
            row["total_active_vehicles"] = (
                row["passenger_cars"]
                + row["light_trucks"]
                + row["heavy_trucks"]
                + row["buses"]
                + row["motorcycles_mopeds"]
                + row["tractors"]
            )
            parsed_data.append(row)

        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(parsed_data, f, ensure_ascii=False, indent=2)

        print(f"Successfully fetched fleet mix data for {len(parsed_data)} counties. Saved to {filepath}.")
        log_fetch(
            source_name="Trafikanalys Fleet Mix (SCB)",
            status="SUCCESS",
            new_records_added=len(parsed_data),
            file_modified=filepath,
        )
        return filepath
    except Exception as e:
        print(f"Failed to fetch fleet mix data: {e}")
        log_fetch(
            source_name="Trafikanalys Fleet Mix (SCB)",
            status="FAILED",
            new_records_added=0,
            error_message=str(e),
        )
        raise


if __name__ == "__main__":
    fetch_vehicle_data()
    fetch_fleet_mix_data()
