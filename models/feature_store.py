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
    # Temporal & calendar
    "day_of_week",
    "is_weekend",
    "is_friday_rush",
    "day_of_year",
    "sin_doy",
    "cos_doy",
    "is_wildlife_rutting_season",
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
        metadata: DataFrame containing incident_date, county_code, county_name, daily_baseline_rate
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
        "incident_date", "county_code", "county_name", "capital", "police_region",
        "daily_baseline_rate", "seasonal_multiplier"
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
        "police_region", "min_lead_hours", "max_lead_hours",
        "daily_baseline_rate", "seasonal_multiplier"
    ]].copy()

    return X_forecast, exposure_offset, metadata
