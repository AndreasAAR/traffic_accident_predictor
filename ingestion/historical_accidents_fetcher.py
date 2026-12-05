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
            
        # If Lan_Manad_PplusS was produced, process continuous monthly time-series
        manad_files = [f for f in saved_files if "Lan_Manad_PplusS" in f]
        if manad_files:
            try:
                process_monthly_strada_dataset(input_file_or_dir=manad_files[0])
            except Exception as pe:
                print(f"Warning: Could not process continuous monthly STRADA parquet: {pe}")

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


def process_monthly_strada_dataset(
    input_file_or_dir: str = "data/trafikanalys",
    centroids_csv: str = "dbt_project/seeds/county_centroids.csv",
    output_parquet: str = "data/trafikanalys/strada_monthly_accidents.parquet",
    output_baseline_csv: str = "dbt_project/seeds/county_monthly_baseline.csv",
) -> pd.DataFrame:
    """
    Transforms multi-year raw STRADA monthly matrices (Lan_Manad_PplusS) into a
    tidy continuous time-series table and saves it as a Parquet dataset.
    Also recalibrates the historical monthly baseline seed dynamically.
    """
    import glob
    import re

    if os.path.isdir(input_file_or_dir):
        files = glob.glob(os.path.join(input_file_or_dir, "Lan_Manad_PplusS_*.json"))
        if not files:
            raise FileNotFoundError(f"No Lan_Manad_PplusS_*.json found in {input_file_or_dir}")
        target_json = sorted(files)[-1]
    else:
        target_json = input_file_or_dir

    if not os.path.exists(centroids_csv):
        raise FileNotFoundError(f"Centroids CSV not found at {centroids_csv}")

    centroids = pd.read_csv(centroids_csv)
    county_map = {row["county_name"].lower().strip(): row["county_code"] for _, row in centroids.iterrows()}

    with open(target_json, "r", encoding="utf-8") as f:
        raw = json.load(f)

    records = []
    for r in raw:
        c_raw = r.get("Sammanvägd skadegrad_Län")
        if not c_raw:
            continue
        c_clean = re.sub(r"([ ]+län|[ ]+ln|s[ ]+län)$", "", str(c_raw), flags=re.IGNORECASE).strip()
        c_match = next((name for name in county_map if name in c_clean.lower() or c_clean.lower() in name), None)
        if not c_match:
            continue

        code = county_map[c_match]
        year = r.get("Allvarligt skadad (ISS 9-)_År") or r.get("Måttligt skadad (ISS 4-8)_År") or r.get("Lindrigt skadad (ISS 1-3)_År")
        if not year or not str(year).replace(".0", "").isdigit():
            continue
        year_int = int(str(year).replace(".0", ""))

        for m in range(1, 13):
            sev = float(r.get(f"Allvarligt skadad (ISS 9-)_{float(m)}") or 0.0)
            mod = float(r.get(f"Måttligt skadad (ISS 4-8)_{float(m)}") or 0.0)
            lgt = float(r.get(f"Lindrigt skadad (ISS 1-3)_{float(m)}") or 0.0)
            tot = sev + mod + lgt
            records.append({
                "county_code": code,
                "county_name": c_match.title(),
                "year": year_int,
                "month": m,
                "year_month": f"{year_int}-{m:02d}",
                "severe_injuries": sev,
                "moderate_injuries": mod,
                "light_injuries": lgt,
                "total_casualties": tot,
            })

    if not records:
        raise ValueError(f"No valid monthly records parsed from {target_json}")

    df = pd.DataFrame(records)
    df = df.sort_values(["county_code", "year", "month"]).reset_index(drop=True)

    # Save continuous monthly time series to Parquet
    os.makedirs(os.path.dirname(output_parquet), exist_ok=True)
    df.to_parquet(output_parquet, index=False, engine="pyarrow", compression="zstd")
    print(f"Saved {len(df)} continuous monthly records to: {output_parquet}")

    # Synchronize baseline seed dynamically
    if output_baseline_csv:
        monthly = df.groupby(["county_code", "month"])["total_casualties"].mean().reset_index()
        annual = monthly.groupby("county_code")["total_casualties"].sum().reset_index().rename(columns={"total_casualties": "annual_count"})
        annual["overall_daily_baseline"] = annual["annual_count"] / 365.25

        merged = pd.merge(monthly, annual, on="county_code")
        merged["daily_baseline_rate"] = (merged["total_casualties"] / 30.4375).round(3)
        merged["seasonal_multiplier"] = (merged["daily_baseline_rate"] / merged["overall_daily_baseline"]).round(3)
        merged["monthly_incident_mean"] = merged["total_casualties"].round(1)

        out = pd.merge(merged, centroids[["county_code", "county_name"]], on="county_code")
        out = out[["county_code", "county_name", "month", "monthly_incident_mean", "daily_baseline_rate", "seasonal_multiplier"]]
        out = out.sort_values(["county_code", "month"])
        os.makedirs(os.path.dirname(output_baseline_csv), exist_ok=True)
        out.to_csv(output_baseline_csv, index=False)
        print(f"Updated dynamic monthly baseline seed at: {output_baseline_csv}")

    return df


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Fetch or Process Monthly STRADA Accidents")
    parser.add_argument("--process-only", action="store_true", help="Only process existing JSON into Parquet/baseline")
    args = parser.parse_args()

    if args.process_only:
        df_proc = process_monthly_strada_dataset()
        print(f"Successfully processed {len(df_proc)} records. Year range: {df_proc['year'].min()} to {df_proc['year'].max()}")
    else:
        excel_file, json_files = fetch_historical_accidents()
        print(f"Successfully saved raw Excel to {excel_file}")
        for f in json_files:
            print(f"Saved parsed table: {f}")

