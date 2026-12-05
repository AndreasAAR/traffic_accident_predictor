{{ config(materialized='table') }}

WITH base_int AS (
    SELECT * FROM {{ ref('int_county_weather_incidents') }}
)

SELECT 
    i.incident_date,
    i.county_code,
    i.county_name,
    i.capital,
    i.centroid_lat,
    i.centroid_lon,
    i.police_region,
    i.registered_passenger_cars,
    i.log_registered_vehicles,
    
    -- Historical 19-Year STRADA Monthly Baseline Anchor
    COALESCE(b.daily_baseline_rate, 2.0) AS daily_baseline_rate,
    COALESCE(b.seasonal_multiplier, 1.0) AS seasonal_multiplier,

    -- Calendar & temporal features
    dayofweek(i.incident_date) AS day_of_week,
    CASE WHEN dayofweek(i.incident_date) IN (0, 6) THEN 1 ELSE 0 END AS is_weekend,
    CASE WHEN dayofweek(i.incident_date) = 5 THEN 1 ELSE 0 END AS is_friday_rush,
    dayofyear(i.incident_date) AS day_of_year,
    round(sin(2.0 * pi() * dayofyear(i.incident_date) / 365.25), 4) AS sin_doy,
    round(cos(2.0 * pi() * dayofyear(i.incident_date) / 365.25), 4) AS cos_doy,
    CASE WHEN month(i.incident_date) IN (10, 11) THEN 1 ELSE 0 END AS is_wildlife_rutting_season,

    -- Weather parameters
    i.avg_temperature_c,
    i.min_temperature_c,
    i.max_temperature_c,
    i.total_precipitation_mm,
    i.max_wind_speed_ms,
    i.max_wind_gust_ms,
    i.avg_relative_humidity_pct,
    i.min_visibility_km,
    i.freezing_precip_hours,
    i.wind_gust_hazard_hours,
    i.near_freezing_humidity_hours,
    i.is_freezing_transition,

    -- 24h Antecedent Weather Signals (Lags)
    i.prev_day_temp_c,
    i.temp_change_24h,
    i.prev_day_precip_mm,
    i.is_ground_freeze_retention,

    -- Composite risk indicators (Specs 4.1)
    CASE 
        WHEN i.min_temperature_c <= 1.0 AND i.avg_relative_humidity_pct >= 85.0 
        THEN round(least(1.0, (i.avg_relative_humidity_pct - 85.0) / 15.0 + i.total_precipitation_mm * 0.2), 3)
        ELSE 0.0 
    END AS road_ice_risk_index,
    CASE WHEN i.total_precipitation_mm >= 5.0 AND i.avg_temperature_c <= 0.0 THEN 1 ELSE 0 END AS is_heavy_snow_alert,
    CASE WHEN i.max_wind_gust_ms >= 15.0 THEN 1 ELSE 0 END AS is_high_wind_alert,
    CASE WHEN i.min_visibility_km <= 2.0 THEN 1 ELSE 0 END AS is_low_visibility_alert,

    -- Target Variables
    i.count_traffic_accidents,
    i.count_traffic_hazards,
    i.total_police_incidents,
    i.count_wildlife_accidents,
    i.count_moose_accidents,
    i.count_deer_accidents,
    i.count_wild_boar_accidents
FROM base_int i
LEFT JOIN {{ ref('int_county_monthly_baseline') }} b
  ON i.county_code = b.county_code
 AND month(i.incident_date) = b.month
