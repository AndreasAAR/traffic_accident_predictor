import os
import sys
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
import json
import requests
from ingestion.db_logger import log_fetch

# SCB / Trafikanalys Table: Personbilar i trafik (PersBilarA) & Multi-Class Fordon i trafik (FordonTrafik)
SCB_VEHICLES_API_URL = "https://api.scb.se/OV0104/v1/doris/sv/ssd/TK/TK1001/TK1001A/PersBilarA"
SCB_FLEET_MIX_API_URL = "https://api.scb.se/OV0104/v1/doris/sv/ssd/TK/TK1001/TK1001A/FordonTrafik"
TRAFA_DATA_API_URL = "https://api.trafa.se/api/data"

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


def _normalize_county_code(raw_county_name: str):
    """Maps Trafikanalys Swedish county label (e.g. 'Stockholms län', 'Dalarnas län') to 2-digit county_code."""
    if not raw_county_name:
        return None
    cleaned = str(raw_county_name).strip()
    if cleaned.lower().endswith(" län"):
        cleaned = cleaned[:-4].strip()
    cleaned_lower = cleaned.lower()
    for code, cname in COUNTY_CODE_TO_NAME.items():
        if cleaned_lower == cname.lower() or cleaned_lower.rstrip("s") == cname.lower():
            return code
    return None


def fetch_driven_mileage_data(output_dir="data/trafikanalys"):
    """
    Fetches county-level average annual driven distance (mkorstr, in 10-km Swedish mil -> km/yr)
    from Trafikanalys Open API (no API key required) across cars, trucks, buses, and motorcycles.
    """
    os.makedirs(output_dir, exist_ok=True)
    filepath = os.path.join(output_dir, "trafa_driven_mileage_by_county.json")

    fallbacks = {
        "car_km_per_yr": 12000.0,
        "truck_km_per_yr": 22000.0,
        "bus_km_per_yr": 45000.0,
        "mc_km_per_yr": 2500.0,
    }
    products = {
        "t10094": "car_km_per_yr",
        "t10092": "truck_km_per_yr",
        "t10091": "bus_km_per_yr",
        "t10093": "mc_km_per_yr",
    }

    by_county = {
        c_code: {
            "county_code": c_code,
            "county_name": c_name,
            "car_km_per_yr": fallbacks["car_km_per_yr"],
            "truck_km_per_yr": fallbacks["truck_km_per_yr"],
            "bus_km_per_yr": fallbacks["bus_km_per_yr"],
            "mc_km_per_yr": fallbacks["mc_km_per_yr"],
            "year": "",
        }
        for c_code, c_name in COUNTY_CODE_TO_NAME.items()
    }

    try:
        for prod, field_name in products.items():
            url = f"{TRAFA_DATA_API_URL}?query={prod}|mkorstr|reglan|ar:senaste"
            resp = requests.get(url, timeout=15)
            resp.raise_for_status()
            data = resp.json()
            for row in data.get("Rows", []):
                by_col = {c.get("Column"): c for c in row.get("Cell", [])}
                reg_cell = by_col.get("reglan", {})
                val_cell = by_col.get("mkorstr", {})
                ar_cell = by_col.get("ar", {})
                c_code = str(reg_cell.get("Name", "")).zfill(2)
                if c_code not in by_county:
                    continue
                raw_val = str(val_cell.get("Value", "")).replace("\xa0", "").replace(" ", "").replace(",", ".")
                try:
                    mil_val = float(raw_val)
                    if mil_val > 0:
                        by_county[c_code][field_name] = round(mil_val * 10.0, 1)
                except (ValueError, TypeError):
                    pass
                if ar_cell.get("Value"):
                    by_county[c_code]["year"] = str(ar_cell.get("Value"))

        parsed_data = [by_county[k] for k in sorted(by_county.keys())]
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(parsed_data, f, ensure_ascii=False, indent=2)

        print(f"Successfully fetched driven mileage for {len(parsed_data)} counties. Saved to {filepath}.")
        log_fetch(
            source_name="Trafikanalys Driven Mileage",
            status="SUCCESS",
            new_records_added=len(parsed_data),
            file_modified=filepath,
        )
        return filepath
    except Exception as e:
        print(f"Warning: Trafa API fetch failed ({e}); writing national fallback mileage table.")
        parsed_data = [by_county[k] for k in sorted(by_county.keys())]
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(parsed_data, f, ensure_ascii=False, indent=2)
        log_fetch(
            source_name="Trafikanalys Driven Mileage",
            status="PARTIAL",
            new_records_added=len(parsed_data),
            file_modified=filepath,
            error_message=str(e),
        )
        return filepath


def build_historical_crash_shares(data_dir="data/trafikanalys"):
    """
    Aggregates 2015-2025 county crash mode shares from local Trafikanalys P+S tables
    (Lan_Fardsatt_PplusS & Lan_Olyckstyp_PplusS), combining light + heavy trucks and
    subtracting non-vehicle pedestrian sidewalk slips (Gående fallolyckor).
    """
    fardsatt_path = os.path.join(data_dir, "Lan_Fardsatt_PplusS_20261009.json")
    olyckstyp_path = os.path.join(data_dir, "Lan_Olyckstyp_PplusS_20261009.json")
    output_path = os.path.join(data_dir, "county_historical_crash_shares.json")

    with open(fardsatt_path, "r", encoding="utf-8") as f:
        f_rows = json.load(f)
    with open(olyckstyp_path, "r", encoding="utf-8") as f:
        o_rows = json.load(f)

    prefixes = [
        "Allvarligt skadad (ISS 9-)_",
        "Måttligt skadad (ISS 4-8)_",
        "Lindrigt skadad (ISS 1-3)_",
    ]

    def _num(val):
        if val is None:
            return 0.0
        try:
            return float(val)
        except (TypeError, ValueError):
            return 0.0

    # Index sidewalk pedestrian falls by (county_code, year)
    ped_falls_by_cy = {}
    for row in o_rows:
        c_code = _normalize_county_code(row.get("Sammanvägd skadegrad_Län"))
        if not c_code:
            continue
        yr = row.get("Allvarligt skadad (ISS 9-)_År") or row.get("Måttligt skadad (ISS 4-8)_År")
        try:
            yr_int = int(yr)
        except (TypeError, ValueError):
            continue
        if not (2015 <= yr_int <= 2025):
            continue
        iss9_falls = _num(row.get("Allvarligt skadad (ISS 9-)_Gående (fallolyckor)"))
        all_falls = sum(_num(row.get(f"{p}Gående (fallolyckor)")) for p in prefixes)
        ped_falls_by_cy[(c_code, yr_int)] = (iss9_falls, all_falls)

    agg = {
        c_code: {
            "car": 0.0,
            "truck": 0.0,
            "vru": 0.0,
            "iss9": 0.0,
            "road_total": 0.0,
        }
        for c_code in COUNTY_CODE_TO_NAME
    }

    for row in f_rows:
        c_code = _normalize_county_code(row.get("Sammanvägd skadegrad_Län"))
        if not c_code:
            continue
        yr = row.get("Allvarligt skadad (ISS 9-)_År") or row.get("Måttligt skadad (ISS 4-8)_År")
        try:
            yr_int = int(yr)
        except (TypeError, ValueError):
            continue
        if not (2015 <= yr_int <= 2025):
            continue

        iss9_falls, all_falls = ped_falls_by_cy.get((c_code, yr_int), (0.0, 0.0))

        car_cnt = sum(_num(row.get(f"{p}Personbil")) for p in prefixes)
        truck_cnt = sum(
            _num(row.get(f"{p}Lastbil (lätt)"))
            + _num(row.get(f"{p}Lastbil (tung)"))
            + _num(row.get(f"{p}Lastbil (okänd)"))
            for p in prefixes
        )
        ped_total = sum(_num(row.get(f"{p}Gående")) for p in prefixes)
        ped_road = max(0.0, ped_total - all_falls)
        vru_cnt = ped_road + sum(
            _num(row.get(f"{p}Cykel"))
            + _num(row.get(f"{p}Elsparkcykel"))
            + _num(row.get(f"{p}Moped"))
            + _num(row.get(f"{p}MC"))
            for p in prefixes
        )
        raw_total = sum(_num(row.get(f"{p}Totalsumma")) for p in prefixes)
        road_total = max(0.0, raw_total - all_falls)
        iss9_road = max(0.0, _num(row.get("Allvarligt skadad (ISS 9-)_Totalsumma")) - iss9_falls)

        agg[c_code]["car"] += car_cnt
        agg[c_code]["truck"] += truck_cnt
        agg[c_code]["vru"] += vru_cnt
        agg[c_code]["iss9"] += iss9_road
        agg[c_code]["road_total"] += road_total

    results = []
    for c_code in sorted(COUNTY_CODE_TO_NAME.keys()):
        a = agg[c_code]
        denom = max(a["road_total"], 1.0)
        results.append({
            "county_code": c_code,
            "county_name": COUNTY_CODE_TO_NAME[c_code],
            "road_casualties_2015_2025": int(round(a["road_total"])),
            "hist_car_crash_share": round(a["car"] / denom, 4),
            "hist_truck_crash_share": round(a["truck"] / denom, 4),
            "hist_vru_crash_share": round(a["vru"] / denom, 4),
            "hist_severe_iss9_share": round(a["iss9"] / denom, 4),
        })

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    print(f"Built historical crash shares (sidewalk slips excluded) for {len(results)} counties: {output_path}")
    return output_path


if __name__ == "__main__":
    fetch_vehicle_data()
    fetch_fleet_mix_data()
    fetch_driven_mileage_data()
    build_historical_crash_shares()
