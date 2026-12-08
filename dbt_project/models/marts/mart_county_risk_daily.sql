{{ config(materialized='table') }}

WITH base_int AS (
    SELECT
        i.*,
        ROUND(
            (24.0 / pi()) * acos(GREATEST(-1.0, LEAST(1.0,
                -tan(radians(i.centroid_lat)) * tan(0.40928 * sin(2.0 * pi() * (dayofyear(i.incident_date) - 81) / 365.25))
            ))),
            2
        ) AS daylight_hours
    FROM {{ ref('int_county_weather_incidents') }} i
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
    i.daily_million_vkt AS base_daily_million_vkt,
    ROUND(i.daily_million_vkt * COALESCE(cal.calendar_vkt_multiplier, 1.0), 4) AS daily_million_vkt,
    ln(GREATEST(i.daily_million_vkt * 1000000.0 * COALESCE(cal.calendar_vkt_multiplier, 1.0), 1000.0)) AS log_daily_vkt,
    i.log_registered_vehicles,
    i.truck_fleet_share,
    i.heavy_freight_share,
    i.two_wheeler_share,
    i.tractor_share,
    i.vehicles_per_capita,
    i.hist_car_crash_share,
    i.hist_truck_crash_share,
    i.hist_vru_crash_share,
    i.hist_severe_iss9_share,
    i.state_road_heavy_truck_share,
    i.territorial_vs_registered_vkt_ratio,
    COALESCE(tour.guest_nights_per_1k_pop, 350.0) AS guest_nights_per_1k_pop,
    COALESCE(tour.tourism_seasonality_index, 1.0) AS tourism_seasonality_index,

    -- Historical Pre-2026 Wildlife Prior (ISO-week granularity)
    COALESCE(wp.wildlife_daily_rate_per_10k_veh, 0.25) AS wildlife_rate_per_10k_veh,
    COALESCE(wp.moose_crash_share, 0.15) AS moose_crash_share,
    COALESCE(wp.roe_deer_share, 0.60) AS roe_deer_share,
    COALESCE(wp.wild_boar_share, 0.08) AS wild_boar_share,
    
    -- Historical 19-Year STRADA Monthly Baseline Anchor (retained in mart only for Horizon B audit)
    COALESCE(b.daily_baseline_rate, 2.0) AS daily_baseline_rate,
    COALESCE(b.seasonal_multiplier, 1.0) AS seasonal_multiplier,

    -- Astronomical Daylight, Twilight & Commute-Window Solar Glare
    i.daylight_hours,
    ROUND(GREATEST(0.0, LEAST(1.0, (10.5 - i.daylight_hours) / 6.5)), 3) AS rush_hour_darkness_index,
    COALESCE(cal.morning_rush_dark_share, 0.0) AS morning_rush_dark_share,
    COALESCE(cal.evening_rush_dark_share, 0.0) AS evening_rush_dark_share,
    COALESCE(cal.commute_sun_glare_hours, 0.0) AS commute_sun_glare_hours,
    COALESCE(cal.is_dst_shift_window, 0) AS is_dst_shift_window,

    -- Calendar & Swedish mobility features
    dayofweek(i.incident_date) AS day_of_week,
    CASE WHEN dayofweek(i.incident_date) IN (0, 6) THEN 1 ELSE 0 END AS is_weekend,
    CASE WHEN dayofweek(i.incident_date) = 5 THEN 1 ELSE 0 END AS is_friday_rush,
    CASE WHEN dayofweek(i.incident_date) = 1 THEN 1 ELSE 0 END AS is_monday_morning,
    CASE WHEN day(i.incident_date) BETWEEN 24 AND 28 THEN 1 ELSE 0 END AS is_payday_window,
    CASE 
        WHEN (month(i.incident_date) = 12 AND day(i.incident_date) >= 20)
          OR (month(i.incident_date) = 1 AND day(i.incident_date) <= 6)
          OR weekofyear(i.incident_date) IN (7, 8, 9, 44)
        THEN 1 ELSE 0 
    END AS is_holiday_travel_window,
    COALESCE(cal.is_red_day, 0) AS is_red_day,
    COALESCE(cal.is_klamdag, 0) AS is_klamdag,
    COALESCE(cal.is_county_school_break, 0) AS is_county_school_break,
    COALESCE(cal.ski_transit_inflow_index, 0.0) AS ski_transit_inflow_index,
    COALESCE(cal.is_holiday_travel_surge, 0) AS is_holiday_travel_surge,
    COALESCE(cal.is_exact_payday_window, 0) AS is_exact_payday_window,
    COALESCE(cal.calendar_vkt_multiplier, 1.0) AS calendar_vkt_multiplier,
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

    -- Trafikverket road-state signals (35-day auto-gated in Python feature store)
    tv_prev.tv_asphalt_minus_air_c,
    tv_prev.tv_subzero_asphalt_share,
    tv_prev.tv_rc_hazard_share,
    tv_cur.tv_severe_roadworks_count,
    CASE
        WHEN tv_prev.road_date IS NOT NULL OR tv_cur.road_date IS NOT NULL THEN 1
        ELSE 0
    END AS tv_has_observation,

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
LEFT JOIN {{ ref('int_county_wildlife_prior') }} wp
  ON i.county_code = wp.county_code
 AND LEAST(weekofyear(i.incident_date)::INTEGER, 52) = wp.iso_week
LEFT JOIN {{ ref('stg_swedish_calendar') }} cal
  ON i.county_code = cal.county_code
 AND i.incident_date = cal.calendar_date
LEFT JOIN {{ ref('stg_trafikverket_road_state') }} tv_prev
  ON i.county_code = tv_prev.county_code
 AND tv_prev.road_date = i.incident_date - INTERVAL 1 DAY
LEFT JOIN {{ ref('stg_trafikverket_road_state') }} tv_cur
  ON i.county_code = tv_cur.county_code
 AND tv_cur.road_date = i.incident_date
LEFT JOIN {{ ref('stg_county_tourism') }} tour
  ON i.county_code = tour.county_code_int
 AND month(i.incident_date) = tour.month
