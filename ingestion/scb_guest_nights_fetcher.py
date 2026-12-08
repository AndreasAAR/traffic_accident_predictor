"""Fetches monthly county guest nights and bed occupancy from SCB PxWebApi (NV1701T5BM)
with optional manual override support from Tillväxtverket 2025+ CSV drops.

Outputs compact 21 x 12 = 252 rows to `data/scb/county_monthly_tourism.json`.
"""

from __future__ import annotations

import collections
import csv
import glob
import json
import os
import sys
from typing import Any, Dict, List, Optional

import requests

sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
from ingestion import db_logger

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CENTROIDS_PATH = os.path.join(REPO_ROOT, "dbt_project", "seeds", "county_centroids.csv")
DEFAULT_POP_PATH = os.path.join(REPO_ROOT, "data", "scb", "scb_population_by_county.json")
DEFAULT_OUTPUT_PATH = os.path.join(REPO_ROOT, "data", "scb", "county_monthly_tourism.json")
DEFAULT_MANUAL_GLOB = os.path.join(REPO_ROOT, "data", "raw_manual", "tillvaxtverket_guest_nights_*.csv")

SCB_TOURISM_URL = "https://api.scb.se/OV0104/v1/doris/sv/ssd/NV/NV1701/NV1701B/NV1701T5BM"
TARGET_YEARS = [2017, 2018, 2019, 2020, 2021]


def _load_centroids(centroids_path: str = CENTROIDS_PATH) -> Dict[str, str]:
    with open(centroids_path, "r", encoding="utf-8") as f:
        return {str(r["county_code"]).zfill(2): r["county_name"].strip() for r in csv.DictReader(f)}


def _load_populations(pop_path: str = DEFAULT_POP_PATH) -> Dict[str, int]:
    if not os.path.exists(pop_path):
        return {}
    with open(pop_path, "r", encoding="utf-8") as f:
        rows = json.load(f)
    return {str(r["county_code"]).zfill(2): int(r["population"]) for r in rows if r.get("population")}


def _build_scb_query(county_codes: List[str], years: List[int] = TARGET_YEARS) -> Dict[str, Any]:
    months = [f"{y}M{m:02d}" for y in years for m in range(1, 13)]
    return {
        "query": [
            {"code": "Region", "selection": {"filter": "item", "values": county_codes}},
            {"code": "ContentsCode", "selection": {"filter": "item", "values": ["NV1701BN", "NV1701BO"]}},
            {"code": "Tid", "selection": {"filter": "item", "values": months}},
        ],
        "response": {"format": "json"},
    }


def _safe_float(val: Any) -> Optional[float]:
    if val is None:
        return None
    s = str(val).strip()
    if s in ("", "..", "-", ".", "None"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def parse_scb_guest_nights_payload(
    payload: Dict[str, Any], valid_codes: set[str]
) -> Dict[tuple[str, int], Dict[str, List[float]]]:
    """Parse SCB PxWeb JSON rows into {(county_code, month): {'nights': [...], 'occ': [...]}}."""
    buckets: Dict[tuple[str, int], Dict[str, List[float]]] = collections.defaultdict(
        lambda: {"nights": [], "occ": []}
    )
    for row in payload.get("data", []):
        keys = row.get("key", [])
        vals = row.get("values", [])
        if len(keys) < 2 or len(vals) < 2:
            continue
        region = str(keys[0]).zfill(2)
        tid = str(keys[1])
        if region not in valid_codes or "M" not in tid:
            continue
        try:
            month = int(tid.split("M")[1])
        except (IndexError, ValueError):
            continue
        nights = _safe_float(vals[0])
        occ = _safe_float(vals[1])
        if nights is not None:
            buckets[(region, month)]["nights"].append(nights)
        if occ is not None:
            buckets[(region, month)]["occ"].append(occ)
    return buckets


def _load_manual_tillvaxtverket_overrides(
    name_to_code: Dict[str, str], manual_glob: str = DEFAULT_MANUAL_GLOB
) -> Dict[tuple[str, int], Dict[str, float]]:
    """Optionally reads user-dropped 2025+ Tillväxtverket CSV exports from data/raw_manual/."""
    overrides: Dict[tuple[str, int], Dict[str, float]] = {}
    for path in sorted(glob.glob(manual_glob)):
        with open(path, "r", encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                raw_code = (row.get("county_code") or "").strip()
                raw_name = (row.get("county_name") or "").strip().lower().removesuffix(" län").rstrip("s")
                code = raw_code.zfill(2) if raw_code else name_to_code.get(raw_name, "")
                if not code:
                    continue
                try:
                    month = int(row.get("month") or 0)
                except ValueError:
                    continue
                if not (1 <= month <= 12):
                    continue
                nights = _safe_float(row.get("guest_nights") or row.get("avg_monthly_guest_nights"))
                occ = _safe_float(row.get("bed_occupancy_pct"))
                if nights is not None:
                    overrides[(code, month)] = {"nights": nights, "occ": occ or 0.0}
    return overrides


def build_monthly_tourism_rows(
    scb_buckets: Dict[tuple[str, int], Dict[str, List[float]]],
    centroids: Dict[str, str],
    populations: Dict[str, int],
    manual_overrides: Optional[Dict[tuple[str, int], Dict[str, float]]] = None,
) -> List[Dict[str, Any]]:
    """Aggregate monthly guest nights per 1k population and county seasonality index."""
    manual_overrides = manual_overrides or {}
    county_month_means: Dict[str, Dict[int, tuple[float, float]]] = collections.defaultdict(dict)

    for code in sorted(centroids.keys()):
        for month in range(1, 13):
            if (code, month) in manual_overrides:
                ov = manual_overrides[(code, month)]
                county_month_means[code][month] = (float(ov["nights"]), float(ov.get("occ", 0.0)))
            else:
                b = scb_buckets.get((code, month), {"nights": [], "occ": []})
                nights_list = b["nights"]
                occ_list = b["occ"]
                avg_n = sum(nights_list) / len(nights_list) if nights_list else 0.0
                avg_o = sum(occ_list) / len(occ_list) if occ_list else 0.0
                county_month_means[code][month] = (avg_n, avg_o)

    rows: List[Dict[str, Any]] = []
    for code in sorted(centroids.keys()):
        pop = populations.get(code, 300000)
        annual_vals = [county_month_means[code][m][0] for m in range(1, 13)]
        annual_mean = sum(annual_vals) / len(annual_vals) if sum(annual_vals) > 0 else 1.0

        for month in range(1, 13):
            avg_nights, avg_occ = county_month_means[code][month]
            rows.append(
                {
                    "county_code": code,
                    "county_name": centroids[code],
                    "month": month,
                    "avg_monthly_guest_nights": round(avg_nights, 1),
                    "guest_nights_per_1k_pop": round(avg_nights / max(pop / 1000.0, 1.0), 2),
                    "tourism_seasonality_index": round(avg_nights / annual_mean, 4) if annual_mean > 0 else 1.0,
                    "bed_occupancy_pct": round(avg_occ, 2),
                }
            )
    return rows


def fetch_and_save_guest_nights(
    output_path: str = DEFAULT_OUTPUT_PATH,
    session: Optional[Any] = None,
    log_to_db: bool = True,
    pop_path: str = DEFAULT_POP_PATH,
    centroids_path: str = CENTROIDS_PATH,
    manual_glob: str = DEFAULT_MANUAL_GLOB,
) -> str:
    """Fetch SCB NV1701T5BM monthly guest nights and save compact county-month JSON."""
    centroids = _load_centroids(centroids_path)
    populations = _load_populations(pop_path)
    name_to_code = {name.lower().rstrip("s"): code for code, name in centroids.items()}

    client = session or requests
    query = _build_scb_query(sorted(centroids.keys()))
    try:
        resp = client.post(SCB_TOURISM_URL, json=query, timeout=25)
        resp.raise_for_status()
        payload = resp.json()
    except Exception as exc:
        if log_to_db:
            db_logger.log_fetch("SCB Monthly Guest Nights", "FAILED", 0, None, str(exc))
        raise

    buckets = parse_scb_guest_nights_payload(payload, set(centroids.keys()))
    manual_overrides = _load_manual_tillvaxtverket_overrides(name_to_code, manual_glob=manual_glob)
    rows = build_monthly_tourism_rows(buckets, centroids, populations, manual_overrides=manual_overrides)

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)

    if log_to_db:
        db_logger.log_fetch(
            "SCB Monthly Guest Nights",
            "SUCCESS",
            new_records_added=len(rows),
            file_modified=output_path,
        )

    print(f"Saved {len(rows)} county-month tourism rows -> {output_path}")
    return output_path


if __name__ == "__main__":
    fetch_and_save_guest_nights()
