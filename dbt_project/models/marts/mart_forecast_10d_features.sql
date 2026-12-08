{{ config(materialized='table') }}

WITH latest_snapshot_ref AS (
    SELECT MAX(reference_time) AS max_ref_time
    FROM {{ ref('stg_smhi_forecasts') }}
),

latest_forecasts AS (
    SELECT f.*
    FROM {{ ref('stg_smhi_forecasts') }} f
    JOIN latest_snapshot_ref r ON f.reference_time = r.max_ref_time
),

daily_forecast_agg AS (
    SELECT 
        county_code,
        county_name,
        reference_time,
        forecast_date,
        min(lead_hours) AS min_lead_hours,
        max(lead_hours) AS max_lead_hours,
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
    FROM latest_forecasts
    GROUP BY county_code, county_name, reference_time, forecast_date
),

forecasts_with_lags AS (
    SELECT 
        f.*,
        COALESCE(LAG(f.avg_temperature_c, 1) OVER (PARTITION BY f.county_code ORDER BY f.forecast_date), f.avg_temperature_c) AS prev_day_temp_c,
        ROUND(f.avg_temperature_c - COALESCE(LAG(f.avg_temperature_c, 1) OVER (PARTITION BY f.county_code ORDER BY f.forecast_date), f.avg_temperature_c), 2) AS temp_change_24h,
        COALESCE(LAG(f.total_precipitation_mm, 1) OVER (PARTITION BY f.county_code ORDER BY f.forecast_date), 0.0) AS prev_day_precip_mm,
        CASE 
            WHEN COALESCE(LAG(f.avg_temperature_c, 1) OVER (PARTITION BY f.county_code ORDER BY f.forecast_date), f.avg_temperature_c) <= 0.0 
             AND f.min_temperature_c <= 0.0 THEN 1 
            ELSE 0 
        END AS is_ground_freeze_retention
    FROM daily_forecast_agg f
),

forecasts_with_daylight AS (
    SELECT
        f.*,
        c.capital,
        c.centroid_lat,
        c.centroid_lon,
        c.police_region,
        ROUND(
            (24.0 / pi()) * acos(GREATEST(-1.0, LEAST(1.0,
                -tan(radians(c.centroid_lat)) * tan(0.40928 * sin(2.0 * pi() * (dayofyear(f.forecast_date) - 81) / 365.25))
            ))),
            2
        ) AS daylight_hours
    FROM forecasts_with_lags f
    JOIN {{ ref('county_centroids') }} c ON f.county_code = c.county_code
),

latest_tv AS (
    SELECT *
    FROM {{ ref('stg_trafikverket_road_state') }}
    QUALIFY ROW_NUMBER() OVER (PARTITION BY county_code ORDER BY road_date DESC) = 1
)

SELECT 
    f.reference_time,
    f.forecast_date,
    f.min_lead_hours,
    f.max_lead_hours,
    f.county_code,
    f.county_name,
    f.capital,
    f.centroid_lat,
    f.centroid_lon,
    f.police_region,
    v.registered_passenger_cars,
    v.daily_million_vkt AS base_daily_million_vkt,
    ROUND(v.daily_million_vkt * COALESCE(cal.calendar_vkt_multiplier, 1.0), 4) AS daily_million_vkt,
    ln(GREATEST(v.daily_million_vkt * 1000000.0 * COALESCE(cal.calendar_vkt_multiplier, 1.0), 1000.0)) AS log_daily_vkt,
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
    v.state_road_heavy_truck_share,
    v.territorial_vs_registered_vkt_ratio,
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
    f.daylight_hours,
    ROUND(GREATEST(0.0, LEAST(1.0, (10.5 - f.daylight_hours) / 6.5)), 3) AS rush_hour_darkness_index,
    COALESCE(cal.morning_rush_dark_share, 0.0) AS morning_rush_dark_share,
    COALESCE(cal.evening_rush_dark_share, 0.0) AS evening_rush_dark_share,
    COALESCE(cal.commute_sun_glare_hours, 0.0) AS commute_sun_glare_hours,
    COALESCE(cal.is_dst_shift_window, 0) AS is_dst_shift_window,

    -- Calendar & Swedish mobility features
    dayofweek(f.forecast_date) AS day_of_week,
    CASE WHEN dayofweek(f.forecast_date) IN (0, 6) THEN 1 ELSE 0 END AS is_weekend,
    CASE WHEN dayofweek(f.forecast_date) = 5 THEN 1 ELSE 0 END AS is_friday_rush,
    CASE WHEN dayofweek(f.forecast_date) = 1 THEN 1 ELSE 0 END AS is_monday_morning,
    CASE WHEN day(f.forecast_date) BETWEEN 24 AND 28 THEN 1 ELSE 0 END AS is_payday_window,
    CASE 
        WHEN (month(f.forecast_date) = 12 AND day(f.forecast_date) >= 20)
          OR (month(f.forecast_date) = 1 AND day(f.forecast_date) <= 6)
          OR weekofyear(f.forecast_date) IN (7, 8, 9, 44)
        THEN 1 ELSE 0 
    END AS is_holiday_travel_window,
    COALESCE(cal.is_red_day, 0) AS is_red_day,
    COALESCE(cal.is_klamdag, 0) AS is_klamdag,
    COALESCE(cal.is_county_school_break, 0) AS is_county_school_break,
    COALESCE(cal.ski_transit_inflow_index, 0.0) AS ski_transit_inflow_index,
    COALESCE(cal.is_holiday_travel_surge, 0) AS is_holiday_travel_surge,
    COALESCE(cal.is_exact_payday_window, 0) AS is_exact_payday_window,
    COALESCE(cal.calendar_vkt_multiplier, 1.0) AS calendar_vkt_multiplier,
    dayofyear(f.forecast_date) AS day_of_year,
    round(sin(2.0 * pi() * dayofyear(f.forecast_date) / 365.25), 4) AS sin_doy,
    round(cos(2.0 * pi() * dayofyear(f.forecast_date) / 365.25), 4) AS cos_doy,
    CASE WHEN month(f.forecast_date) IN (10, 11) THEN 1 ELSE 0 END AS is_wildlife_rutting_season,

    -- Weather parameters
    f.avg_temperature_c,
    f.min_temperature_c,
    f.max_temperature_c,
    f.total_precipitation_mm,
    f.max_wind_speed_ms,
    f.max_wind_gust_ms,
    f.avg_relative_humidity_pct,
    f.min_visibility_km,
    f.freezing_precip_hours,
    f.wind_gust_hazard_hours,
    f.near_freezing_humidity_hours,
    f.is_freezing_transition,

    -- 24h Antecedent Weather Signals (Lags)
    f.prev_day_temp_c,
    f.temp_change_24h,
    f.prev_day_precip_mm,
    f.is_ground_freeze_retention,

    -- Composite risk indicators
    CASE 
        WHEN f.min_temperature_c <= 1.0 AND f.avg_relative_humidity_pct >= 85.0 
        THEN round(least(1.0, (f.avg_relative_humidity_pct - 85.0) / 15.0 + f.total_precipitation_mm * 0.2), 3)
        ELSE 0.0 
    END AS road_ice_risk_index,
    CASE WHEN f.total_precipitation_mm >= 5.0 AND f.avg_temperature_c <= 0.0 THEN 1 ELSE 0 END AS is_heavy_snow_alert,
    CASE WHEN f.max_wind_gust_ms >= 15.0 THEN 1 ELSE 0 END AS is_high_wind_alert,
    CASE WHEN f.min_visibility_km <= 2.0 THEN 1 ELSE 0 END AS is_low_visibility_alert,

    -- Trafikverket operational signals (RWIS/väglag gated to T+1; scheduled roadworks across T+1..T+10)
    CASE
        WHEN tv.road_date IS NOT NULL AND f.forecast_date <= tv.road_date + INTERVAL 1 DAY
        THEN COALESCE(tv.tv_asphalt_minus_air_c, 0.0)
        ELSE 0.0
    END AS tv_asphalt_minus_air_c,
    CASE
        WHEN tv.road_date IS NOT NULL AND f.forecast_date <= tv.road_date + INTERVAL 1 DAY
        THEN COALESCE(tv.tv_subzero_asphalt_share, 0.0)
        ELSE 0.0
    END AS tv_subzero_asphalt_share,
    CASE
        WHEN tv.road_date IS NOT NULL AND f.forecast_date <= tv.road_date + INTERVAL 1 DAY
        THEN COALESCE(tv.tv_rc_hazard_share, 0.0)
        ELSE 0.0
    END AS tv_rc_hazard_share,
    COALESCE(tv.tv_scheduled_roadworks_10d, tv.tv_severe_roadworks_count, 0) AS tv_severe_roadworks_count
FROM forecasts_with_daylight f
LEFT JOIN {{ ref('stg_vehicle_exposure') }} v ON f.county_code = v.county_code
LEFT JOIN {{ ref('int_county_monthly_baseline') }} b
  ON f.county_code = b.county_code
 AND month(f.forecast_date) = b.month
LEFT JOIN {{ ref('int_county_wildlife_prior') }} wp
  ON f.county_code = wp.county_code
 AND LEAST(weekofyear(f.forecast_date)::INTEGER, 52) = wp.iso_week
LEFT JOIN {{ ref('stg_swedish_calendar') }} cal
  ON f.county_code = cal.county_code
 AND f.forecast_date = cal.calendar_date
LEFT JOIN latest_tv tv
  ON f.county_code = tv.county_code
LEFT JOIN {{ ref('stg_county_tourism') }} tour
  ON f.county_code = tour.county_code_int
 AND month(f.forecast_date) = tour.month
ORDER BY f.forecast_date, f.county_code
