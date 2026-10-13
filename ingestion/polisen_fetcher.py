import os
import sys
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
import json
import requests
from collections import defaultdict
from ingestion.db_logger import log_fetch

POLISEN_API_URL = "https://polisen.se/api/events"

def fetch_and_save_events(output_dir="data/polisen"):
    """
    Fetches events from Polisen API, deduplicates them against historical data, 
    and saves them into monthly partitioned JSON files.
    """
    os.makedirs(output_dir, exist_ok=True)
    
    try:
        response = requests.get(POLISEN_API_URL, timeout=10)
        response.raise_for_status()
        
        events = response.json()
        
        # Group incoming events by month
        # Polisen datetime format is e.g. "2026-10-07 16:21:00 +02:00"
        events_by_month = defaultdict(list)
        for event in events:
            dt_str = event.get("datetime")
            if dt_str and len(dt_str) >= 7:
                # Extract YYYY-MM and convert to YYYY_MM
                month_key = dt_str[:7].replace("-", "_") 
                events_by_month[month_key].append(event)
                
        total_new_events = 0
        last_modified_file = None
        
        for month_key, month_events in events_by_month.items():
            filepath = os.path.join(output_dir, f"polisen_events_{month_key}.json")
            
            # Load existing data for this month
            existing_events = {}
            if os.path.exists(filepath):
                with open(filepath, "r", encoding="utf-8") as f:
                    try:
                        data = json.load(f)
                        for e in data:
                            existing_events[e["id"]] = e
                    except json.JSONDecodeError:
                        print(f"Could not read {filepath}. Starting fresh for this month.")
                        
            new_events_in_month = 0
            
            # Deduplicate and add new events
            for event in month_events:
                event_id = event.get("id")
                if event_id not in existing_events:
                    existing_events[event_id] = {
                        "id": event_id,
                        "datetime": event.get("datetime"),
                        "name": event.get("name"),
                        "summary": event.get("summary"),
                        "url": event.get("url"),
                        "type": event.get("type"),
                        "location": event.get("location")
                    }
                    new_events_in_month += 1
                    total_new_events += 1
                    
            # If there were new events, write the updated list back to the file
            if new_events_in_month > 0 or not os.path.exists(filepath):
                sorted_events = sorted(existing_events.values(), key=lambda x: x.get("datetime", ""), reverse=True)
                with open(filepath, "w", encoding="utf-8") as f:
                    json.dump(sorted_events, f, ensure_ascii=False, indent=2)
                print(f"[{month_key}] Added {new_events_in_month} new events. Total: {len(sorted_events)}")
                last_modified_file = filepath
            else:
                print(f"[{month_key}] No new events.")

        print(f"Total new events added across all months: {total_new_events}")
        
        # Log Success
        log_fetch(
            source_name="Polisen API",
            status="SUCCESS",
            new_records_added=total_new_events,
            file_modified=last_modified_file
        )
        return last_modified_file
        
    except Exception as e:
        print(f"Failed to fetch Polisen events: {e}")
        # Log Failure
        log_fetch(
            source_name="Polisen API",
            status="FAILED",
            new_records_added=0,
            error_message=str(e)
        )
        raise e

if __name__ == "__main__":
    fetch_and_save_events()
