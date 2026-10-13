import os
import json
import requests
import pandas as pd
import io
import datetime
import sys
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
from ingestion.db_logger import log_fetch

DEFAULT_URL = "https://www.transportstyrelsen.se/globalassets/global/press/statistik/olycksstatistik/regional_arsstatistik.xlsx"
SOURCE_NAME = "Trafikanalys Accidents (Transportstyrelsen)"

def fetch_historical_accidents(output_dir="data/trafikanalys", excel_url=DEFAULT_URL):
    """
    Fetches the regional yearly accident statistics Excel file from Transportstyrelsen,
    saves the raw Excel file, and parses all sheets into structured JSON tables.
    """
    os.makedirs(output_dir, exist_ok=True)
    
    timestamp = datetime.datetime.now().strftime("%Y%m%d")
    excel_filepath = os.path.join(output_dir, f"regional_arsstatistik_{timestamp}.xlsx")
    
    try:
        # Download the Excel file
        response = requests.get(excel_url, timeout=15)
        response.raise_for_status()
        
        with open(excel_filepath, "wb") as f:
            f.write(response.content)
            
        # Read the downloaded Excel file
        xl = pd.ExcelFile(excel_filepath)
        saved_files = []
        
        for sheet_name in xl.sheet_names:
            if sheet_name == 'Info':
                continue
                
            df = xl.parse(sheet_name, header=None)
            
            if df.empty or 0 not in df.columns:
                continue
                
            # Find the row containing 'Län' in the first column
            lan_rows = df[df[0].astype(str).str.strip() == 'Län']
            if lan_rows.empty:
                continue
                
            header_idx = lan_rows.index[0]
            
            # Determine column headers
            row_vals = df.iloc[header_idx].astype(str).tolist()
            
            # If there are duplicate headers in this row, we combine with the previous row
            # This is common in sheets with multiple tables side-by-side (like Allvarligt skadad, Måttligt skadad)
            if len(row_vals) != len(set(row_vals)) and header_idx > 0:
                prev_row = df.iloc[header_idx - 1].ffill().fillna('').astype(str)
                new_header = []
                for p, c in zip(prev_row, row_vals):
                    p_clean = str(p).strip().replace('\n', ' ')
                    c_clean = str(c).strip().replace('\n', ' ')
                    if p_clean and p_clean != 'nan':
                        new_header.append(f"{p_clean}_{c_clean}")
                    else:
                        new_header.append(c_clean)
                row_vals = new_header
                
            # Deduplicate column names completely just to be safe
            seen = {}
            dedup_header = []
            for col in row_vals:
                col_clean = col.strip()
                if col_clean == 'nan':
                    col_clean = 'unknown'
                if col_clean in seen:
                    seen[col_clean] += 1
                    dedup_header.append(f"{col_clean}_{seen[col_clean]}")
                else:
                    seen[col_clean] = 0
                    dedup_header.append(col_clean)
                    
            df.columns = dedup_header
            
            # Drop preamble
            df = df.iloc[header_idx + 1:].reset_index(drop=True)
            
            # Forward fill 'Län'
            df.iloc[:, 0] = df.iloc[:, 0].ffill()
            
            # Drop rows where 'År' is not valid (nan) or Län is invalid
            # Typically the second column is 'År'
            year_col = df.columns[1]
            df = df[df[year_col].astype(str).str.replace('.0', '', regex=False).str.isdigit()]
            
            # Filter out sum rows
            df = df[~df.iloc[:, 0].astype(str).str.lower().isin(['nan', 'summa', 'okänt län', 'okänt'])]
            
            # Clean up column names and sheet names for file writing
            clean_sheet_name = (
                sheet_name.replace(' ', '_')
                .replace('+', 'plus')
                .replace('(', '')
                .replace(')', '')
                .replace('å', 'a').replace('ä', 'a').replace('ö', 'o')
                .replace('Å', 'A').replace('Ä', 'A').replace('Ö', 'O')
            )
            
            output_file = os.path.join(output_dir, f"{clean_sheet_name}_{timestamp}.json")
            df.to_json(output_file, orient='records', force_ascii=False, indent=2)
            saved_files.append(output_file)
            
        log_fetch(
            source_name=SOURCE_NAME,
            status="SUCCESS",
            new_records_added=len(saved_files),
            file_modified=excel_filepath
        )
        return excel_filepath, saved_files
    except Exception as e:
        log_fetch(
            source_name=SOURCE_NAME,
            status="FAILED",
            new_records_added=0,
            error_message=str(e)
        )
        raise e

if __name__ == "__main__":
    excel_file, json_files = fetch_historical_accidents()
    print(f"Successfully saved raw Excel to {excel_file}")
    for f in json_files:
        print(f"Saved parsed table: {f}")
