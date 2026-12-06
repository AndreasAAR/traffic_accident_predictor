{{ config(materialized='view') }}

WITH daily_weather AS (
    SELECT 
        county_code,
        forecast_date AS incident_date,
        round(avg(temperature_c), 2) AS avg_temperature_c,
        round(min(temperature_c), 2) AS min_temperature_c,
        round(max(temperature_c), 2) AS max_temperature_c,
        round(sum(precipitation_mm), 2) AS total_precipitation_mm,
        round(max(wind_speed_ms), 2) AS max_wind_speed_ms,
        round(max(wind_gust_ms), 2) AS max_wind_gust_ms,
        round(avg(relative_humidity_pct), 1) AS avg_relative_humidity_pct,
        round(min(visibility_km), 2) AS min_visibility_km,
        sum(is_freezing_precip) AS freezing_precip_hours,
        sum(is_wind_gust_hazard) AS wind_gust_hazard_hours,
        sum(is_near_freezing_high_humidity) AS near_freezing_humidity_hours,
        CASE 
            WHEN min(temperature_c) < 0.0 AND max(temperature_c) > 0.0 THEN 1 
            ELSE 0 
        END AS is_freezing_transition
    FROM {{ ref('stg_smhi_forecasts') }}
    WHERE lead_hours <= 48
    GROUP BY county_code, forecast_date
),

daily_police AS (
    SELECT 
        county_code,
        event_date AS incident_date,
        count(CASE WHEN incident_category = 'traffic_accident' THEN 1 END) AS count_traffic_accidents,
        count(CASE WHEN incident_category = 'traffic_hazard' THEN 1 END) AS count_traffic_hazards,
        count(*) AS total_police_incidents
    FROM {{ ref('stg_polisen_events') }}
    WHERE county_code IS NOT NULL
      AND event_date IS NOT NULL
    GROUP BY county_code, event_date
),

daily_wildlife AS (
    SELECT 
        county_code,
        incident_date,
        count(*) AS count_wildlife_accidents,
        count(CASE WHEN animal_category = 'moose' THEN 1 END) AS count_moose_accidents,
        count(CASE WHEN animal_category = 'roe_deer' THEN 1 END) AS count_deer_accidents,
        count(CASE WHEN animal_category = 'wild_boar' THEN 1 END) AS count_wild_boar_accidents
    FROM {{ ref('stg_viltolyckor') }}
    WHERE county_code IS NOT NULL
      AND incident_date IS NOT NULL
    GROUP BY county_code, incident_date
)

SELECT 
    w.incident_date,
    c.county_code,
    c.county_name,
    c.capital,
    c.centroid_lat,
    c.centroid_lon,
    c.police_region,
    v.registered_passenger_cars,
    v.daily_million_vkt,
    v.log_daily_vkt,
    v.log_registered_vehicles,
    v.truck_fleet_share,
    v.heavy_freight_share,
    v.two_wheeler_share,
    v.tractor_share,
    v.vehicles_per_capita,
    v.hist_car_crash_share,
    v.hist_truck_crash_share,
    v.hist_vru_crash_share,
    v.hist_severe_iss9_share,
    w.avg_temperature_c,
    w.min_temperature_c,
    w.max_temperature_c,
    w.total_precipitation_mm,
    w.max_wind_speed_ms,
    w.max_wind_gust_ms,
    w.avg_relative_humidity_pct,
    w.min_visibility_km,
    w.freezing_precip_hours,
    w.wind_gust_hazard_hours,
    w.near_freezing_humidity_hours,
    w.is_freezing_transition,
    -- 24h Weather Memory & Transitions (Lags)
    COALESCE(LAG(w.avg_temperature_c, 1) OVER (PARTITION BY w.county_code ORDER BY w.incident_date), w.avg_temperature_c) AS prev_day_temp_c,
    ROUND(w.avg_temperature_c - COALESCE(LAG(w.avg_temperature_c, 1) OVER (PARTITION BY w.county_code ORDER BY w.incident_date), w.avg_temperature_c), 2) AS temp_change_24h,
    COALESCE(LAG(w.total_precipitation_mm, 1) OVER (PARTITION BY w.county_code ORDER BY w.incident_date), 0.0) AS prev_day_precip_mm,
    CASE 
        WHEN COALESCE(LAG(w.avg_temperature_c, 1) OVER (PARTITION BY w.county_code ORDER BY w.incident_date), w.avg_temperature_c) <= 0.0 
         AND w.min_temperature_c <= 0.0 THEN 1 
        ELSE 0 
    END AS is_ground_freeze_retention,
    -- Police targets
    COALESCE(p.count_traffic_accidents, 0) AS count_traffic_accidents,
    COALESCE(p.count_traffic_hazards, 0) AS count_traffic_hazards,
    COALESCE(p.total_police_incidents, 0) AS total_police_incidents,
    -- Wildlife targets
    COALESCE(wl.count_wildlife_accidents, 0) AS count_wildlife_accidents,
    COALESCE(wl.count_moose_accidents, 0) AS count_moose_accidents,
    COALESCE(wl.count_deer_accidents, 0) AS count_deer_accidents,
    COALESCE(wl.count_wild_boar_accidents, 0) AS count_wild_boar_accidents
FROM daily_weather w
JOIN {{ ref('county_centroids') }} c ON w.county_code = c.county_code
LEFT JOIN {{ ref('stg_vehicle_exposure') }} v ON w.county_code = v.county_code
LEFT JOIN daily_police p 
  ON w.county_code = p.county_code 
 AND w.incident_date = p.incident_date
LEFT JOIN daily_wildlife wl 
  ON w.county_code = wl.county_code 
 AND w.incident_date = wl.incident_date
WHERE w.incident_date < CURRENT_DATE
  AND w.incident_date <= (SELECT MAX(event_date) FROM {{ ref('stg_polisen_events') }})
  AND w.incident_date IN (SELECT DISTINCT event_date FROM {{ ref('stg_polisen_events') }} WHERE event_date IS NOT NULL)
