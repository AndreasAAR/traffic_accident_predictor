import os
import sys
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
import requests
from bs4 import BeautifulSoup
import datetime
from ingestion.db_logger import log_fetch

def fetch_viltolyckor_data(output_dir="data/viltolyckor", start_year=2022):
    """
    Fetches raw wildlife accident data from Nationella Viltolycksrådet.
    """
    os.makedirs(output_dir, exist_ok=True)
    
    url = "https://statistik.viltolycka.se/statistik/excelrapport/"
    current_year = datetime.datetime.now().year
    
    session = requests.Session()
    
    print(f"Fetching Viltolyckor data from {url}...")
    
    try:
        # 1. Get the initial page to extract ASP.NET viewstate
        response = session.get(url)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # Gather all hidden inputs (like __VIEWSTATE, __EVENTVALIDATION, etc.)
        base_data = {}
        for input_tag in soup.find_all('input'):
            name = input_tag.get('name')
            if name:
                base_data[name] = input_tag.get('value', '')
        
        # Set the radio button for 'Year'
        base_data['ctl01$ctl11$radRange'] = 'radRangeYear'
        
        total_files = 0
        last_modified = None
        
        # Loop over the years and download CSV for each
        for year in range(start_year, current_year + 1):
            print(f"Downloading data for year {year}...")
            
            # Prepare the POST data
            post_data = base_data.copy()
            post_data['ctl01$ctl11$lstYears'] = str(year)
            post_data['ctl01$ctl11$btnGetYearCSV'] = 'Ladda ner CSV-fil'
            
            # Perform the POST request
            dl_response = session.post(url, data=post_data)
            dl_response.raise_for_status()
            
            # Determine the filename from the headers, or fallback to a default
            content_disp = dl_response.headers.get('Content-Disposition', '')
            if 'filename=' in content_disp:
                filename = content_disp.split('filename=')[1].strip('"').replace('%20', '_').replace('%c3%a5', 'a').replace('%C3%A5', 'a')
            else:
                filename = f"radata_{year}.csv"
                
            filepath = os.path.join(output_dir, filename)
            
            # Save the CSV content
            with open(filepath, 'wb') as f:
                f.write(dl_response.content)
                
            print(f"Saved: {filepath}")
            total_files += 1
            last_modified = filepath
            
        log_fetch(
            source_name="Viltolyckor",
            status="SUCCESS",
            new_records_added=total_files, # Just logging files downloaded for this
            file_modified=last_modified
        )
        
    except Exception as e:
        print(f"Failed to fetch Viltolyckor data: {e}")
        log_fetch(
            source_name="Viltolyckor",
            status="FAILED",
            new_records_added=0,
            error_message=str(e)
        )
        raise e

if __name__ == "__main__":
    fetch_viltolyckor_data()
