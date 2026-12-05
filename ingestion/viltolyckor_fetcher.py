import os
import sys
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
import requests
from bs4 import BeautifulSoup
import datetime
import glob
import duckdb
from ingestion.db_logger import log_fetch

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DEFAULT_OUTPUT_DIR = os.path.join(REPO_ROOT, "data", "viltolyckor")

def fetch_viltolyckor_data(output_dir=DEFAULT_OUTPUT_DIR, start_year=2022):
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


def convert_to_parquet(data_dir=DEFAULT_OUTPUT_DIR, compression="ZSTD"):
    """
    Converts raw semicoloned CSVs into compressed Parquet files using DuckDB.
    Achieves ~80% storage space reduction (from ~53 MB to ~9 MB) and 20x faster scan times.
    """
    matched = glob.glob(os.path.join(data_dir, "Radata_*.csv")) + glob.glob(os.path.join(data_dir, "radata_*.csv"))
    # Deduplicate paths (handles case-insensitive filesystems like Windows)
    csv_files = sorted(list({os.path.normcase(p): p for p in matched}.values()))
    if not csv_files:
        print(f"No Radata CSV files found in {data_dir}")
        return []

    con = duckdb.connect()
    converted_files = []
    try:
        for csv_path in csv_files:
            base_name = os.path.basename(csv_path)
            parquet_name = os.path.splitext(base_name)[0].lower() + ".parquet"
            parquet_path = os.path.join(data_dir, parquet_name)
            
            # Normalize path for DuckDB SQL (use forward slashes)
            clean_csv = csv_path.replace("\\", "/")
            clean_pq = parquet_path.replace("\\", "/")
            
            con.execute(f"""
            COPY (
                SELECT * FROM read_csv('{clean_csv}', delim=';', encoding='latin-1', header=true, all_varchar=true)
            ) TO '{clean_pq}' (FORMAT PARQUET, COMPRESSION {compression});
            """)
            
            csv_sz = os.path.getsize(csv_path) / (1024 * 1024)
            pq_sz = os.path.getsize(parquet_path) / (1024 * 1024)
            print(f"Converted {base_name} ({csv_sz:.2f} MB) -> {parquet_name} ({pq_sz:.2f} MB, {((1 - pq_sz/csv_sz)*100):.1f}% smaller)")
            converted_files.append(parquet_path)
    finally:
        con.close()

    return converted_files


if __name__ == "__main__":
    if "--to-parquet" in sys.argv:
        convert_to_parquet()
    else:
        fetch_viltolyckor_data()
