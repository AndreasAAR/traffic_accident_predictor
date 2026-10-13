import os
import sys
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
import json
import requests
from ingestion.db_logger import log_fetch

SCB_API_URL = "https://api.scb.se/OV0104/v1/doris/en/ssd/BE/BE0101/BE0101A/BefolkningNy"
SOURCE_NAME = "SCB Population"

def fetch_population_data(output_dir="data/scb"):
    """
    Fetches the latest population data by county from Statistics Sweden (SCB).
    """
    # Query for all counties (codes 01 to 25, though some numbers are skipped)
    # Using wildcard '*' for Region to get all available regions,
    # and filtering later for 2-digit county codes.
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
          "code": "ContentsCode",
          "selection": {
            "filter": "item",
            "values": ["BE0101N1"]
          }
        },
        {
          "code": "Tid",
          "selection": {
            "filter": "top",
            "values": ["1"]  # Get the most recent year
          }
        }
      ],
      "response": {
        "format": "json"
      }
    }

    try:
        response = requests.post(SCB_API_URL, json=query, timeout=10)
        response.raise_for_status()
        
        response_data = response.json()
        parsed_data = []
        
        for item in response_data.get("data", []):
            keys = item.get("key", [])
            values = item.get("values", [])
            
            if len(keys) >= 3 and len(values) >= 1:
                region_code = keys[0]
                year = keys[2]
                population = int(values[0])
                
                # We only want counties (Län) which have 2-digit codes in SCB
                if len(region_code) == 2 and region_code.isdigit():
                    parsed_data.append({
                        "county_code": region_code,
                        "population": population,
                        "year": year
                    })

        os.makedirs(output_dir, exist_ok=True)
        filepath = os.path.join(output_dir, "scb_population_by_county.json")
        
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(parsed_data, f, ensure_ascii=False, indent=2)
            
        log_fetch(
            source_name=SOURCE_NAME,
            status="SUCCESS",
            new_records_added=len(parsed_data),
            file_modified=filepath
        )
        return filepath
    except Exception as e:
        log_fetch(
            source_name=SOURCE_NAME,
            status="FAILED",
            new_records_added=0,
            error_message=str(e)
        )
        raise e

if __name__ == "__main__":
    fetch_population_data()
