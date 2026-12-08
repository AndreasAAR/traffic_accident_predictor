"""Scrapes Trafikverket's official annual state-road territorial VKT workbook
('Trafikarbetet på det statliga vägnätet per län') from bransch.trafikverket.se.

Solves registration-county vs. transit-corridor distortion by measuring actual
driven vehicle-km (all vehicles & heavy freight) on state roads inside each county.
"""

from __future__ import annotations

import csv
import io
import json
import os
import re
import sys
from typing import Any, Dict, List, Optional
from urllib.parse import urljoin

import openpyxl
import requests

sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
from ingestion import db_logger

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CENTROIDS_PATH = os.path.join(REPO_ROOT, "dbt_project", "seeds", "county_centroids.csv")
DEFAULT_OUTPUT_PATH = os.path.join(REPO_ROOT, "data", "trafikverket", "county_territorial_vkt.json")

TRAFIKVERKET_PAGE_URL = (
    "https://bransch.trafikverket.se/tjanster/trafiktjanster/vagtrafik--och-hastighetsdata/trafikarbete/"
)
FALLBACK_XLSX_URL = (
    "https://bransch.trafikverket.se/contentassets/519b4d99986e4bbdb710d40e984b055f/"
    "trafikarbetet-pa-statliga-vagnatet-under-aren-2010---2025.xlsx"
)
XLSX_HREF_RE = re.compile(
    r'href=["\']([^"\']*trafikarbete[^"\']*\.xlsx)["\']',
    re.IGNORECASE,
)
TA_SHEET_RE = re.compile(r"^TA\s+(\d{4})$", re.IGNORECASE)


def _load_name_lookup(centroids_path: str = CENTROIDS_PATH) -> Dict[str, Dict[str, str]]:
    lookup: Dict[str, Dict[str, str]] = {}
    with open(centroids_path, "r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            code = str(row["county_code"]).zfill(2)
            cname = row["county_name"].strip()
            norm = cname.lower().rstrip("s")
            lookup[norm] = {"county_code": code, "county_name": cname}
    return lookup


def discover_latest_xlsx_url(html: str, page_url: str = TRAFIKVERKET_PAGE_URL) -> str:
    """Extract the Trafikarbete Excel download URL from bransch.trafikverket.se HTML."""
    matches = XLSX_HREF_RE.findall(html or "")
    if not matches:
        return FALLBACK_XLSX_URL
    return urljoin(page_url, matches[0])


def parse_territorial_vkt_workbook(
    xlsx_bytes: bytes,
    name_lookup: Dict[str, Dict[str, str]],
) -> List[Dict[str, Any]]:
    """Parse the latest 'TA YYYY' sheet Län table into 21 canonical county records."""
    wb = openpyxl.load_workbook(io.BytesIO(xlsx_bytes), data_only=True)
    ta_sheets = []
    for name in wb.sheetnames:
        m = TA_SHEET_RE.match(name.strip())
        if m:
            ta_sheets.append((int(m.group(1)), name))

    if not ta_sheets:
        raise ValueError(f"No 'TA YYYY' sheets found in workbook: {wb.sheetnames}")

    latest_year, latest_sheet = max(ta_sheets, key=lambda x: x[0])
    ws = wb[latest_sheet]

    in_lan_section = False
    rows: List[Dict[str, Any]] = []
    for raw_row in ws.iter_rows(values_only=True):
        label = str(raw_row[0]).strip() if raw_row and raw_row[0] is not None else ""
        if not label:
            continue
        if label.lower() == "län":
            in_lan_section = True
            continue
        if in_lan_section:
            if label.lower().startswith("totalt") or label.lower() == "kommun":
                break
            clean_key = re.sub(r"\s+län$", "", label, flags=re.IGNORECASE).strip().lower().rstrip("s")
            match = name_lookup.get(clean_key)
            if not match:
                continue
            total_mvkt = float(raw_row[1] or 0.0)
            heavy_mvkt = float(raw_row[2] or 0.0)
            daily_mvkt = total_mvkt / 365.25
            heavy_share = (heavy_mvkt / total_mvkt) if total_mvkt > 0 else 0.0
            rows.append(
                {
                    "county_code": match["county_code"],
                    "county_name": match["county_name"],
                    "year": latest_year,
                    "state_road_annual_million_vkt": round(total_mvkt, 2),
                    "state_road_daily_million_vkt": round(daily_mvkt, 4),
                    "state_road_heavy_truck_annual_mvkt": round(heavy_mvkt, 2),
                    "state_road_heavy_truck_share": round(heavy_share, 4),
                }
            )

    if len(rows) != 21:
        raise ValueError(f"Expected 21 counties from '{latest_sheet}', parsed {len(rows)}")
    rows.sort(key=lambda r: r["county_code"])
    return rows


def fetch_and_save_territorial_vkt(
    output_path: str = DEFAULT_OUTPUT_PATH,
    session: Optional[Any] = None,
    log_to_db: bool = True,
    centroids_path: str = CENTROIDS_PATH,
) -> str:
    """Scrape the latest Trafikverket state-road VKT Excel and write 21-county JSON."""
    name_lookup = _load_name_lookup(centroids_path)
    client = session or requests
    headers = {"User-Agent": "Mozilla/5.0"}

    try:
        page_resp = client.get(TRAFIKVERKET_PAGE_URL, headers=headers, timeout=20)
        xlsx_url = (
            discover_latest_xlsx_url(page_resp.text)
            if page_resp.status_code == 200
            else FALLBACK_XLSX_URL
        )
        xlsx_resp = client.get(xlsx_url, headers=headers, timeout=25)
        xlsx_resp.raise_for_status()
        rows = parse_territorial_vkt_workbook(xlsx_resp.content, name_lookup)
    except Exception as exc:
        if log_to_db:
            db_logger.log_fetch("Trafikverket Territorial VKT", "FAILED", 0, None, str(exc))
        raise

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)

    if log_to_db:
        db_logger.log_fetch(
            "Trafikverket Territorial VKT",
            "SUCCESS",
            new_records_added=len(rows),
            file_modified=output_path,
        )

    print(f"Saved {len(rows)} territorial state-road VKT rows (TA {rows[0]['year']}) -> {output_path}")
    return output_path


if __name__ == "__main__":
    fetch_and_save_territorial_vkt()
