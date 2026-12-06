import os
import json
import duckdb
import pandas as pd
from typing import Tuple, Dict, Any

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DEFAULT_DB_PATH = os.path.join(REPO_ROOT, "data", "lakehouse.duckdb")
DEFAULT_CRASH_SHARES_PATH = os.path.join(REPO_ROOT, "data", "trafikanalys", "county_historical_crash_shares.json")

# County centroid coordinates (centroid_lat, centroid_lon) are intentionally excluded so trees
# cannot memorize county names/locations and must learn from traffic, daylight, and weather signals.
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
    "truck_fleet_share",
    "two_wheeler_share",
    "tractor_share",
    "vehicles_per_capita",
    # Pre-2026 historical crash & wildlife priors (sidewalk slips excluded)
    "wildlife_rate_per_10k_veh",
    "moose_crash_share",
    "hist_truck_crash_share",
    "hist_vru_crash_share",
    "hist_severe_iss9_share",
]

FEATURE_METADATA: Dict[str, Dict[str, str]] = {
    "avg_temperature_c": {"label": "Mean Air Temperature", "description": "Average daily forecast temperature at the county center (°C)."},
    "min_temperature_c": {"label": "Minimum Temperature", "description": "Coldest forecast hour of the day (°C), capturing overnight frost."},
    "max_temperature_c": {"label": "Maximum Temperature", "description": "Warmest forecast hour of the day (°C), indicating daytime melt."},
    "total_precipitation_mm": {"label": "Total Precipitation", "description": "24-hour forecast rain, sleet, or snow water equivalent (mm)."},
    "max_wind_speed_ms": {"label": "Peak Sustained Wind", "description": "Highest forecast 10-minute mean wind speed (m/s)."},
    "max_wind_gust_ms": {"label": "Peak Wind Gust", "description": "Strongest forecast wind gust (m/s), affecting high-sided vehicles."},
    "avg_relative_humidity_pct": {"label": "Relative Humidity", "description": "Daily mean relative humidity (%), needed for frost and mist."},
    "min_visibility_km": {"label": "Minimum Visibility", "description": "Lowest forecast visibility (km), flagging fog or blowing snow."},
    "freezing_precip_hours": {"label": "Freezing Precip Hours", "description": "Hours with precipitation at or below 0°C (snow or freezing rain)."},
    "wind_gust_hazard_hours": {"label": "High-Wind Hours", "description": "Forecast hours with wind gusts at or above 15 m/s."},
    "near_freezing_humidity_hours": {"label": "Damp Near-Zero Hours", "description": "Hours between -2°C and +2°C with high humidity (>=85%), prime black-ice weather."},
    "is_freezing_transition": {"label": "Freeze–Thaw Crossing", "description": "1 if temperature crosses 0°C during the day, creating refreeze (halka) risk."},
    "road_ice_risk_index": {"label": "Road Ice Risk Index", "description": "Composite score combining near-zero temperature, humidity, and precipitation."},
    "is_heavy_snow_alert": {"label": "Heavy Snow Flag", "description": "1 when >=5 mm of precipitation falls at freezing temperatures."},
    "is_high_wind_alert": {"label": "High Wind Flag", "description": "1 when peak gusts reach or exceed 15 m/s."},
    "is_low_visibility_alert": {"label": "Low Visibility Flag", "description": "1 when forecast visibility drops to 2 km or below."},
    "prev_day_temp_c": {"label": "Yesterday Mean Temp", "description": "Prior day's temperature (°C), reflecting lingering cold road surfaces."},
    "temp_change_24h": {"label": "24h Temp Swing", "description": "Temperature change from yesterday to today (°C)."},
    "prev_day_precip_mm": {"label": "Yesterday Precip", "description": "Prior day's rain/snow total (mm), leaving wet surfaces that can freeze."},
    "is_ground_freeze_retention": {"label": "Frozen Ground Retention", "description": "1 when both yesterday and today stay at or below 0°C."},
    "daylight_hours": {"label": "Daylight Duration", "description": "Astronomical hours between sunrise and sunset at the county's latitude."},
    "rush_hour_darkness_index": {"label": "Commute Darkness Index", "description": "0–1 score measuring how much of morning and evening rush hour occurs in darkness."},
    "day_of_week": {"label": "Day of Week", "description": "Numeric weekday (0=Sunday .. 6=Saturday) capturing weekly traffic rhythm."},
    "is_weekend": {"label": "Weekend Flag", "description": "1 on Saturdays and Sundays when commuter rush drops."},
    "is_friday_rush": {"label": "Friday Afternoon Rush", "description": "1 on Fridays when weekend travel and highway volume peak."},
    "is_monday_morning": {"label": "Monday Commute Flag", "description": "1 on Mondays when commercial and commuter traffic restarts."},
    "is_payday_window": {"label": "Payday Window", "description": "1 during days 24–28 of the month (löningshelg travel and shopping surge)."},
    "is_holiday_travel_window": {"label": "Holiday Travel Window", "description": "1 during major Swedish school breaks and winter holiday travel weeks."},
    "day_of_year": {"label": "Day of Year", "description": "Calendar day (1–365) tracking seasonal progression."},
    "sin_doy": {"label": "Seasonal Cycle (Sine)", "description": "Smooth yearly cycle coordinate paired with cosine for continuous seasons."},
    "cos_doy": {"label": "Seasonal Cycle (Cosine)", "description": "Smooth yearly cycle coordinate peaking in winter/summer."},
    "is_wildlife_rutting_season": {"label": "Autumn Wildlife Season", "description": "1 during October–November when moose and deer movement peaks."},
    "truck_fleet_share": {"label": "Combined Truck Fleet Share", "description": "Share of light and heavy trucks in the county's active vehicle fleet."},
    "two_wheeler_share": {"label": "Motorcycle & Moped Share", "description": "Share of motorcycles and mopeds registered in the county."},
    "tractor_share": {"label": "Tractor & A-Traktor Share", "description": "Share of tractors and slow-moving vehicles in the regional fleet."},
    "vehicles_per_capita": {"label": "Vehicles per Resident", "description": "Active vehicles divided by county population, indicating car dependency."},
    "wildlife_rate_per_10k_veh": {"label": "Historical Wildlife Rate", "description": "Pre-2026 county-month wildlife collisions per 10,000 vehicles."},
    "moose_crash_share": {"label": "Moose Collision Share", "description": "Historical share of county wildlife crashes involving moose (high severity)."},
    "hist_truck_crash_share": {"label": "Historical Truck Crash Share", "description": "2015–2025 county share of road casualties involving light or heavy trucks."},
    "hist_vru_crash_share": {"label": "Historical Cyclist/Pedestrian Share", "description": "2015–2025 county share of road crashes involving cyclists, scooters, MC, or pedestrians (sidewalk slips excluded)."},
    "hist_severe_iss9_share": {"label": "Historical Severe Injury Share", "description": "2015–2025 county share of road casualties classified as severe (ISS 9+, sidewalk slips excluded)."},
}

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
        X: Feature DataFrame (all-cause signals, excluding county coordinates)
        y: Target series (counts)
        exposure_offset: np.log(daily_vehicle_km) for Poisson link offset
        metadata: DataFrame containing incident_date, county_code, county_name, capital, police_region, daily_million_vkt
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
    exposure_offset = df["log_daily_vkt"].copy() if "log_daily_vkt" in df.columns else df["log_registered_vehicles"].copy()
    meta_cols = ["incident_date", "county_code", "county_name", "capital", "police_region"]
    if "daily_million_vkt" in df.columns:
        meta_cols.append("daily_million_vkt")
    metadata = df[meta_cols].copy()

    return X, y, exposure_offset, metadata


def load_forecast_features(
    db_path: str = DEFAULT_DB_PATH,
) -> Tuple[pd.DataFrame, pd.Series, pd.DataFrame]:
    """
    Loads forward-looking 10-day features from mart_forecast_10d_features.

    Returns:
        X_forecast: Feature DataFrame aligned with FEATURE_COLUMNS
        exposure_offset: np.log(daily_vehicle_km)
        metadata: DataFrame containing forecast metadata, lead hours, and daily_million_vkt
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
    exposure_offset = df["log_daily_vkt"].copy() if "log_daily_vkt" in df.columns else df["log_registered_vehicles"].copy()
    meta_cols = [
        "reference_time", "forecast_date", "county_code", "county_name", "capital",
        "police_region", "min_lead_hours", "max_lead_hours"
    ]
    if "daily_million_vkt" in df.columns:
        meta_cols.append("daily_million_vkt")
    metadata = df[meta_cols].copy()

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


def load_historical_crash_shares(filepath: str = DEFAULT_CRASH_SHARES_PATH) -> list:
    """Loads precomputed 2015–2025 county crash mode shares (sidewalk slips excluded)."""
    if not os.path.exists(filepath):
        return []
    with open(filepath, "r", encoding="utf-8") as f:
        return json.load(f)
