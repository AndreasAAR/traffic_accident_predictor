import os
import duckdb
import pandas as pd
from typing import Tuple, List, Optional

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DEFAULT_DB_PATH = os.path.join(REPO_ROOT, "data", "lakehouse.duckdb")

FEATURE_COLUMNS = [
    # Meteorological signals
    "avg_temperature_c",
    "min_temperature_c",
    "max_temperature_c",
    "total_precipitation_mm",
    "max_wind_speed_ms",
    "max_wind_gust_ms",
    "avg_relative_humidity_pct",
    "min_visibility_km",
    "freezing_precip_hours",
    "wind_gust_hazard_hours",
    "near_freezing_humidity_hours",
    "is_freezing_transition",
    "road_ice_risk_index",
    "is_heavy_snow_alert",
    "is_high_wind_alert",
    "is_low_visibility_alert",
    # 24h Antecedent Weather Signals (Lags)
    "prev_day_temp_c",
    "temp_change_24h",
    "prev_day_precip_mm",
    "is_ground_freeze_retention",
    # Daylight & astronomical twilight
    "daylight_hours",
    "rush_hour_darkness_index",
    # Temporal & Swedish mobility calendar
    "day_of_week",
    "is_weekend",
    "is_friday_rush",
    "is_monday_morning",
    "is_payday_window",
    "is_holiday_travel_window",
    "day_of_year",
    "sin_doy",
    "cos_doy",
    "is_wildlife_rutting_season",
    # Multi-class fleet & exposure structure
    "heavy_freight_share",
    "two_wheeler_share",
    "tractor_share",
    "vehicles_per_capita",
    # Pre-2026 historical wildlife prior
    "wildlife_rate_per_10k_veh",
    "moose_crash_share",
    # Spatial coordinates
    "centroid_lat",
    "centroid_lon",
]

TARGET_COLUMNS = {
    "traffic_accidents": "count_traffic_accidents",
    "traffic_hazards": "count_traffic_hazards",
    "police_incidents": "total_police_incidents",
    "wildlife_accidents": "count_wildlife_accidents",
    "moose_accidents": "count_moose_accidents",
    "deer_accidents": "count_deer_accidents",
}


def get_db_connection(db_path: str = DEFAULT_DB_PATH) -> duckdb.DuckDBPyConnection:
    """Connect to lakehouse DuckDB and set search path to dbt_project."""
    con = duckdb.connect(db_path, read_only=True)
    dbt_dir = os.path.join(REPO_ROOT, "dbt_project").replace("\\", "/")
    con.execute(f"SET file_search_path = '{dbt_dir}'")
    return con


def load_training_data(
    db_path: str = DEFAULT_DB_PATH,
    target: str = "traffic_accidents",
) -> Tuple[pd.DataFrame, pd.Series, pd.Series, pd.DataFrame]:
    """
    Loads daily historical training matrix from mart_county_risk_daily.
    
    Returns:
        X: Feature DataFrame containing meteorological, lag, baseline, temporal, and spatial signals
        y: Target series (counts)
        exposure_offset: np.log(registered_vehicles) for Poisson link offset
        metadata: DataFrame containing incident_date, county_code, county_name, capital, police_region
    """
    if target not in TARGET_COLUMNS:
        raise ValueError(f"Unknown target '{target}'. Valid targets: {list(TARGET_COLUMNS.keys())}")
    
    target_col = TARGET_COLUMNS[target]
    con = get_db_connection(db_path)
    try:
        query = "SELECT * FROM mart_county_risk_daily ORDER BY incident_date, county_code"
        df = con.execute(query).fetchdf()
    finally:
        con.close()

    if df.empty:
        raise RuntimeError("No records found in mart_county_risk_daily. Run dbt build first.")

    X = df[FEATURE_COLUMNS].copy()
    y = df[target_col].copy()
    exposure_offset = df["log_registered_vehicles"].copy()
    metadata = df[[
        "incident_date", "county_code", "county_name", "capital", "police_region"
    ]].copy()

    return X, y, exposure_offset, metadata


def load_forecast_features(
    db_path: str = DEFAULT_DB_PATH,
) -> Tuple[pd.DataFrame, pd.Series, pd.DataFrame]:
    """
    Loads forward-looking 10-day NWP features from mart_forecast_10d_features.
    
    Returns:
        X_forecast: Feature DataFrame aligned with FEATURE_COLUMNS
        exposure_offset: np.log(registered_vehicles)
        metadata: DataFrame containing forecast metadata, baseline rates, and lead hours
    """
    con = get_db_connection(db_path)
    try:
        query = "SELECT * FROM mart_forecast_10d_features ORDER BY forecast_date, county_code"
        df = con.execute(query).fetchdf()
    finally:
        con.close()

    if df.empty:
        raise RuntimeError("No records found in mart_forecast_10d_features. Run dbt build first.")

    X_forecast = df[FEATURE_COLUMNS].copy()
    exposure_offset = df["log_registered_vehicles"].copy()
    metadata = df[[
        "reference_time", "forecast_date", "county_code", "county_name", "capital",
        "police_region", "min_lead_hours", "max_lead_hours"
    ]].copy()

    return X_forecast, exposure_offset, metadata


VEHICLE_LABELS = {
    "passenger_car": "Passenger Car",
    "heavy_truck": "Heavy Truck",
    "bicycle_scooter": "Bicycle / E-Scooter",
    "motorcycle_moped": "MC / Moped",
    "tractor_work_vehicle": "Tractor / A-Traktor",
    "pedestrian": "Pedestrian",
    "bus": "Bus",
    "rail": "Rail / Tram",
}


def load_observed_crash_profile(db_path: str = DEFAULT_DB_PATH) -> dict:
    """
    Aggregates observed vehicle-type involvement and injury/blockage rates from
    scraped Polisen editorial articles in stg_polisen_articles.
    """
    con = get_db_connection(db_path)
    try:
        summary_row = con.execute("""
            SELECT
                COUNT(*) AS total_articles,
                MIN(event_date) AS date_min,
                MAX(event_date) AS date_max,
                AVG(CASE WHEN has_injury THEN 1.0 ELSE 0.0 END) AS injury_share,
                AVG(CASE WHEN has_road_blockage THEN 1.0 ELSE 0.0 END) AS blockage_share,
                AVG(CASE WHEN is_multi_vehicle_type THEN 1.0 ELSE 0.0 END) AS multi_share
            FROM stg_polisen_articles
            WHERE has_traffic_incident = TRUE OR event_type LIKE 'Trafikolycka%'
        """).fetchone()

        total_articles = int(summary_row[0] or 0) if summary_row else 0
        if total_articles == 0:
            return {
                "total_articles": 0,
                "date_min": "",
                "date_max": "",
                "injury_share_pct": 0.0,
                "blockage_share_pct": 0.0,
                "multi_vehicle_share_pct": 0.0,
                "vehicle_breakdown": [],
            }

        rows = con.execute("""
            SELECT
                vt AS vehicle_class,
                COUNT(*) AS incident_count,
                AVG(CASE WHEN has_injury THEN 1.0 ELSE 0.0 END) AS injury_rate,
                AVG(CASE WHEN has_road_blockage THEN 1.0 ELSE 0.0 END) AS blockage_rate
            FROM (
                SELECT
                    UNNEST(vehicle_types) AS vt,
                    has_injury,
                    has_road_blockage
                FROM stg_polisen_articles
                WHERE (has_traffic_incident = TRUE OR event_type LIKE 'Trafikolycka%')
                  AND vehicle_types IS NOT NULL
            ) t
            GROUP BY vt
            ORDER BY incident_count DESC, vt ASC
        """).fetchall()
    finally:
        con.close()

    vehicle_breakdown = []
    for v_class, cnt, inj_rate, blk_rate in rows:
        cnt_int = int(cnt or 0)
        vehicle_breakdown.append({
            "vehicle_class": str(v_class),
            "label": VEHICLE_LABELS.get(str(v_class), str(v_class).replace("_", " ").title()),
            "incident_count": cnt_int,
            "share_pct": round((cnt_int / total_articles) * 100.0, 1),
            "injury_rate_pct": round(float(inj_rate or 0.0) * 100.0, 1),
            "blockage_rate_pct": round(float(blk_rate or 0.0) * 100.0, 1),
        })

    return {
        "total_articles": total_articles,
        "date_min": str(summary_row[1] or "")[:10],
        "date_max": str(summary_row[2] or "")[:10],
        "injury_share_pct": round(float(summary_row[3] or 0.0) * 100.0, 1),
        "blockage_share_pct": round(float(summary_row[4] or 0.0) * 100.0, 1),
        "multi_vehicle_share_pct": round(float(summary_row[5] or 0.0) * 100.0, 1),
        "vehicle_breakdown": vehicle_breakdown,
    }
