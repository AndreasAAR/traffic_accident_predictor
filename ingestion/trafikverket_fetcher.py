"""Compact 21-county Trafikverket Open API road-state ingestion.

Fetches WeatherMeasurepoint (road surface temp & grip), RoadCondition (väglag),
and Situation (Vägarbete & Hinder; excludes ephemeral live Olycka) from
`https://api.trafikinfo.trafikverket.se/v2/data.json`, aggregates into compact
21-county summaries, and stores idempotent hourly snapshots partitioned by month.
"""

from __future__ import annotations

import csv
import datetime as dt
import json
import os
import re
import sys
from typing import Any, Dict, List, Optional, Set, Tuple

import requests

sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
from ingestion import db_logger

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DEFAULT_OUTPUT_DIR = os.path.join(REPO_ROOT, "data", "trafikverket")
CENTROIDS_PATH = os.path.join(REPO_ROOT, "dbt_project", "seeds", "county_centroids.csv")
TRAFIKVERKET_API_URL = "https://api.trafikinfo.trafikverket.se/v2/data.json"
WKT_POINT_RE = re.compile(r"POINT\s*\(\s*([-+]?\d+(?:\.\d+)?)\s+([-+]?\d+(?:\.\d+)?)\s*\)", re.IGNORECASE)


def get_api_key(repo_root: str = REPO_ROOT) -> str:
    """Resolve TRAFIKVERKET_API_KEY from environment or local .env file."""
    key = os.environ.get("TRAFIKVERKET_API_KEY", "").strip()
    if key:
        return key
    env_path = os.path.join(repo_root, ".env")
    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                stripped = line.strip()
                if not stripped or stripped.startswith("#"):
                    continue
                if stripped.startswith("TRAFIKVERKET_API_KEY="):
                    return stripped.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def load_county_centroids(centroids_path: str = CENTROIDS_PATH) -> List[Dict[str, Any]]:
    """Load the 21 Swedish counties and their centroids."""
    counties: List[Dict[str, Any]] = []
    with open(centroids_path, "r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            counties.append(
                {
                    "county_code": str(row["county_code"]).zfill(2),
                    "county_name": row["county_name"].strip(),
                    "centroid_lat": float(row["centroid_lat"]),
                    "centroid_lon": float(row["centroid_lon"]),
                }
            )
    return counties


def parse_wkt_point(wkt_str: Optional[str]) -> Optional[Tuple[float, float]]:
    """Parse WKT 'POINT (lon lat)' into (lat, lon) tuple."""
    if not wkt_str or not isinstance(wkt_str, str):
        return None
    m = WKT_POINT_RE.search(wkt_str)
    if not m:
        return None
    lon = float(m.group(1))
    lat = float(m.group(2))
    return (lat, lon)


def assign_nearest_county(lat: float, lon: float, centroids: List[Dict[str, Any]]) -> str:
    """Return county_code of the nearest county centroid."""
    best = min(
        centroids,
        key=lambda c: (lat - c["centroid_lat"]) ** 2 + (lon - c["centroid_lon"]) ** 2,
    )
    return best["county_code"]


def _post_query(xml_body: str, session: Optional[Any] = None) -> Dict[str, Any]:
    client = session or requests
    resp = client.post(
        TRAFIKVERKET_API_URL,
        data=xml_body.encode("utf-8"),
        headers={"Content-Type": "text/xml"},
        timeout=25,
    )
    resp.raise_for_status()
    payload = resp.json()
    results = payload.get("RESPONSE", {}).get("RESULT", [])
    return results[0] if results else {}


def query_weather_measurepoints(api_key: str, session: Optional[Any] = None) -> List[Dict[str, Any]]:
    xml_body = f"""<REQUEST>
  <LOGIN authenticationkey="{api_key}" />
  <QUERY objecttype="WeatherMeasurepoint" schemaversion="2.1" limit="1500">
    <INCLUDE>Id</INCLUDE>
    <INCLUDE>Geometry.WGS84</INCLUDE>
    <INCLUDE>Observation.Air.Temperature.Value</INCLUDE>
    <INCLUDE>Observation.Surface.Temperature.Value</INCLUDE>
    <INCLUDE>Observation.Surface.Grip.Value</INCLUDE>
    <INCLUDE>Observation.Surface.Ice</INCLUDE>
  </QUERY>
</REQUEST>"""
    return _post_query(xml_body, session=session).get("WeatherMeasurepoint", [])


def query_road_conditions(api_key: str, session: Optional[Any] = None) -> List[Dict[str, Any]]:
    xml_body = f"""<REQUEST>
  <LOGIN authenticationkey="{api_key}" />
  <QUERY objecttype="RoadCondition" schemaversion="1.2" limit="1500">
    <INCLUDE>Id</INCLUDE>
    <INCLUDE>CountyNo</INCLUDE>
    <INCLUDE>ConditionCode</INCLUDE>
    <INCLUDE>ConditionText</INCLUDE>
  </QUERY>
</REQUEST>"""
    return _post_query(xml_body, session=session).get("RoadCondition", [])


def query_situations(api_key: str, session: Optional[Any] = None) -> List[Dict[str, Any]]:
    xml_body = f"""<REQUEST>
  <LOGIN authenticationkey="{api_key}" />
  <QUERY objecttype="Situation" namespace="road.trafficinfo" schemaversion="1.6" limit="2500">
    <INCLUDE>Deviation.Id</INCLUDE>
    <INCLUDE>Deviation.MessageType</INCLUDE>
    <INCLUDE>Deviation.SeverityCode</INCLUDE>
    <INCLUDE>Deviation.CountyNo</INCLUDE>
    <INCLUDE>Deviation.StartTime</INCLUDE>
    <INCLUDE>Deviation.EndTime</INCLUDE>
    <INCLUDE>Deviation.NumberOfLanesRestricted</INCLUDE>
  </QUERY>
</REQUEST>"""
    return _post_query(xml_body, session=session).get("Situation", [])


def aggregate_weather_measurepoints(
    stations: List[Dict[str, Any]], centroids: List[Dict[str, Any]]
) -> Dict[str, Dict[str, Any]]:
    """Aggregate roadside RWIS weather station observations per county."""
    buckets: Dict[str, Dict[str, Any]] = {
        c["county_code"]: {
            "station_count": 0,
            "surf_temps": [],
            "air_temps": [],
            "diffs": [],
            "grips": [],
            "subzero_asphalt_stations": 0,
            "ice_station_count": 0,
        }
        for c in centroids
    }

    for st in stations:
        coords = parse_wkt_point((st.get("Geometry") or {}).get("WGS84"))
        if coords is None:
            continue
        code = assign_nearest_county(coords[0], coords[1], centroids)
        b = buckets[code]
        b["station_count"] += 1

        obs = st.get("Observation") or {}
        air_t = ((obs.get("Air") or {}).get("Temperature") or {}).get("Value")
        surf = obs.get("Surface") or {}
        surf_t = (surf.get("Temperature") or {}).get("Value")
        grip = (surf.get("Grip") or {}).get("Value")
        ice_flag = surf.get("Ice")

        if air_t is not None:
            b["air_temps"].append(float(air_t))
        if surf_t is not None:
            st_val = float(surf_t)
            b["surf_temps"].append(st_val)
            if st_val <= 0.0:
                b["subzero_asphalt_stations"] += 1
            if air_t is not None:
                b["diffs"].append(st_val - float(air_t))
        if grip is not None:
            b["grips"].append(float(grip))
        if ice_flag is True or (isinstance(ice_flag, dict) and ice_flag.get("Value")):
            b["ice_station_count"] += 1

    out: Dict[str, Dict[str, Any]] = {}
    for code, b in buckets.items():
        st_cnt = b["station_count"]
        surf_temps = b["surf_temps"]
        air_temps = b["air_temps"]
        diffs = b["diffs"]
        grips = b["grips"]
        out[code] = {
            "rwis_station_count": st_cnt,
            "rwis_subzero_asphalt_stations": b["subzero_asphalt_stations"],
            "rwis_ice_station_count": b["ice_station_count"],
            "rwis_min_asphalt_temp_c": round(min(surf_temps), 2) if surf_temps else None,
            "rwis_mean_asphalt_temp_c": round(sum(surf_temps) / len(surf_temps), 2) if surf_temps else None,
            "rwis_mean_air_temp_c": round(sum(air_temps) / len(air_temps), 2) if air_temps else None,
            "rwis_mean_asphalt_minus_air_c": round(sum(diffs) / len(diffs), 2) if diffs else None,
            "rwis_min_road_grip": round(min(grips), 3) if grips else None,
        }
    return out


def aggregate_road_conditions(
    conditions: List[Dict[str, Any]], valid_codes: Set[str]
) -> Dict[str, Dict[str, Any]]:
    """Aggregate RoadCondition (väglag) segment counts per county."""
    out: Dict[str, Dict[str, Any]] = {
        code: {
            "rc_total_segments": 0,
            "rc_normal_segments": 0,
            "rc_difficult_segments": 0,
            "rc_very_difficult_segments": 0,
            "rc_ice_snow_segments": 0,
            "rc_hazard_share": 0.0,
        }
        for code in valid_codes
    }

    for rc in conditions:
        cond_code = int(rc.get("ConditionCode") or 1)
        for raw_c in rc.get("CountyNo") or []:
            code = str(raw_c).zfill(2)
            if code not in out:
                continue
            row = out[code]
            row["rc_total_segments"] += 1
            if cond_code == 1:
                row["rc_normal_segments"] += 1
            elif cond_code == 2:
                row["rc_difficult_segments"] += 1
            elif cond_code == 3:
                row["rc_very_difficult_segments"] += 1
            elif cond_code >= 4:
                row["rc_ice_snow_segments"] += 1

    for code, row in out.items():
        tot = row["rc_total_segments"]
        if tot > 0:
            hazardous = tot - row["rc_normal_segments"]
            row["rc_hazard_share"] = round(hazardous / tot, 4)
    return out


def _parse_iso_date(iso_str: Optional[str]) -> Optional[dt.date]:
    if not iso_str or not isinstance(iso_str, str) or len(iso_str) < 10:
        return None
    try:
        return dt.date.fromisoformat(iso_str[:10])
    except ValueError:
        return None


def aggregate_situations(
    situations: List[Dict[str, Any]], valid_codes: Set[str], ref_date: dt.date
) -> Dict[str, Dict[str, int]]:
    """Deduplicate and aggregate planned Vägarbete & Hinder per county (excludes Olycka)."""
    out: Dict[str, Dict[str, int]] = {
        code: {
            "active_roadworks_count": 0,
            "severe_roadworks_count": 0,
            "scheduled_roadworks_10d": 0,
            "active_obstacles_count": 0,
        }
        for code in valid_codes
    }
    seen_devs: Set[str] = set()
    horizon_start = ref_date + dt.timedelta(days=1)
    horizon_end = ref_date + dt.timedelta(days=10)

    for sit in situations:
        for d in sit.get("Deviation") or []:
            dev_id = str(d.get("Id") or "").strip()
            if dev_id:
                if dev_id in seen_devs:
                    continue
                seen_devs.add(dev_id)

            msg_type = d.get("MessageType", "")
            if msg_type not in ("Vägarbete", "Hinder"):
                continue

            severity = int(d.get("SeverityCode") or 0)
            lanes_restricted = int(d.get("NumberOfLanesRestricted") or 0)
            start_d = _parse_iso_date(d.get("StartTime"))
            end_d = _parse_iso_date(d.get("EndTime"))

            overlaps_10d = (
                (start_d is None or start_d <= horizon_end)
                and (end_d is None or end_d >= horizon_start)
            )
            is_severe = severity >= 4 or lanes_restricted >= 1

            for raw_c in d.get("CountyNo") or []:
                code = str(raw_c).zfill(2)
                if code not in out:
                    continue
                if msg_type == "Vägarbete":
                    out[code]["active_roadworks_count"] += 1
                    if is_severe:
                        out[code]["severe_roadworks_count"] += 1
                    if overlaps_10d:
                        out[code]["scheduled_roadworks_10d"] += 1
                elif msg_type == "Hinder":
                    out[code]["active_obstacles_count"] += 1
    return out


def fetch_and_save_trafikverket(
    output_dir: str = DEFAULT_OUTPUT_DIR,
    now_utc: Optional[dt.datetime] = None,
    session: Optional[Any] = None,
    log_to_db: bool = True,
    api_key: Optional[str] = None,
) -> Optional[str]:
    """Fetch Trafikverket road state, aggregate by 21 counties, and write monthly snapshot."""
    resolved_key = api_key if api_key is not None else get_api_key()
    if not resolved_key:
        print("TRAFIKVERKET_API_KEY not set; skipping Trafikverket road-state fetch.")
        return None

    now = (now_utc or dt.datetime.now(dt.timezone.utc)).astimezone(dt.timezone.utc)
    snapshot_hour = now.strftime("%Y-%m-%dT%H:00:00Z")
    month_tag = now.strftime("%Y_%m")
    output_path = os.path.join(output_dir, f"trafikverket_road_state_{month_tag}.json")

    centroids = load_county_centroids()
    valid_codes = {c["county_code"] for c in centroids}

    try:
        wms = query_weather_measurepoints(resolved_key, session=session)
        rcs = query_road_conditions(resolved_key, session=session)
        sits = query_situations(resolved_key, session=session)
    except Exception as exc:
        if log_to_db:
            db_logger.log_fetch("Trafikverket Open API", "FAILED", 0, None, str(exc))
        raise

    rwis_by_county = aggregate_weather_measurepoints(wms, centroids)
    rc_by_county = aggregate_road_conditions(rcs, valid_codes)
    sit_by_county = aggregate_situations(sits, valid_codes, ref_date=now.date())

    county_rows: List[Dict[str, Any]] = []
    for c in sorted(centroids, key=lambda x: x["county_code"]):
        code = c["county_code"]
        merged = {
            "county_code": code,
            "county_name": c["county_name"],
            **rwis_by_county[code],
            **rc_by_county[code],
            **sit_by_county[code],
        }
        county_rows.append(merged)

    snapshot = {
        "snapshot_hour_utc": snapshot_hour,
        "fetched_at_utc": now.isoformat(),
        "raw_counts": {
            "weather_measurepoints": len(wms),
            "road_conditions": len(rcs),
            "situations": len(sits),
        },
        "counties": county_rows,
    }

    os.makedirs(output_dir, exist_ok=True)
    existing: List[Dict[str, Any]] = []
    if os.path.exists(output_path):
        try:
            with open(output_path, "r", encoding="utf-8") as f:
                existing = json.load(f)
        except json.JSONDecodeError:
            existing = []

    by_hour = {item["snapshot_hour_utc"]: item for item in existing if "snapshot_hour_utc" in item}
    is_new_hour = snapshot_hour not in by_hour
    by_hour[snapshot_hour] = snapshot
    ordered = [by_hour[k] for k in sorted(by_hour.keys())]

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(ordered, f, ensure_ascii=False, separators=(",", ":"))

    if log_to_db:
        db_logger.log_fetch(
            "Trafikverket Open API",
            "SUCCESS",
            new_records_added=len(county_rows) if is_new_hour else 0,
            file_modified=output_path,
        )

    size_kb = round(os.path.getsize(output_path) / 1024.0, 1)
    print(
        f"Saved compact Trafikverket snapshot ({snapshot_hour}, 21 counties, {size_kb} KB) -> {output_path}"
    )
    return output_path


if __name__ == "__main__":
    fetch_and_save_trafikverket()
