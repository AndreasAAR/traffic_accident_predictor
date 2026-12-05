{{ config(materialized='view') }}

WITH raw_snapshots AS (
    SELECT 
        TRY_CAST(fetched_at AS TIMESTAMP) AS fetched_at,
        TRY_CAST(reference_time AS TIMESTAMP) AS reference_time,
        forecasts::JSON AS forecasts_json
    FROM read_json('../data/smhi/forecasts/forecasts_20261*.json.gz', columns={fetched_at: 'VARCHAR', reference_time: 'VARCHAR', forecasts: 'JSON'})
),

county_forecasts AS (
    SELECT 
        s.fetched_at,
        s.reference_time,
        unnest(json_keys(s.forecasts_json)) AS county_name,
        (s.forecasts_json -> unnest(json_keys(s.forecasts_json)) -> 'timeSeries')::JSON AS timeseries_json
    FROM raw_snapshots s
),

hourly_forecasts AS (
    SELECT 
        cf.fetched_at,
        cf.reference_time,
        cf.county_name,
        unnest(from_json(cf.timeseries_json, '["JSON"]')) AS point_json
    FROM county_forecasts cf
),

parsed_forecasts AS (
    SELECT 
        h.fetched_at,
        h.reference_time,
        c.county_code,
        COALESCE(c.county_name, h.county_name) AS county_name,
        TRY_CAST(h.point_json->>'time' AS TIMESTAMP) AS forecast_time,
        TRY_CAST(h.point_json->>'time' AS DATE) AS forecast_date,
        TRY_CAST(h.point_json->'data'->>'air_temperature' AS DOUBLE) AS temperature_c,
        TRY_CAST(h.point_json->'data'->>'wind_speed' AS DOUBLE) AS wind_speed_ms,
        TRY_CAST(h.point_json->'data'->>'wind_speed_of_gust' AS DOUBLE) AS wind_gust_ms,
        TRY_CAST(h.point_json->'data'->>'relative_humidity' AS DOUBLE) AS relative_humidity_pct,
        TRY_CAST(h.point_json->'data'->>'visibility_in_air' AS DOUBLE) AS visibility_km,
        TRY_CAST(h.point_json->'data'->>'precipitation_amount_mean' AS DOUBLE) AS precipitation_mm,
        TRY_CAST(h.point_json->'data'->>'precipitation_frozen_part' AS DOUBLE) AS frozen_precip_part,
        TRY_CAST(h.point_json->'data'->>'predominant_precipitation_type_at_surface' AS INTEGER) AS precip_type,
        TRY_CAST(h.point_json->'data'->>'thunderstorm_probability' AS INTEGER) AS thunderstorm_prob,
        TRY_CAST(h.point_json->'data'->>'symbol_code' AS INTEGER) AS weather_symbol
    FROM hourly_forecasts h
    LEFT JOIN {{ ref('county_centroids') }} c
      ON lower(trim(h.county_name)) = lower(trim(c.county_name))
    QUALIFY ROW_NUMBER() OVER (
        PARTITION BY h.reference_time, h.county_name, TRY_CAST(h.point_json->>'time' AS TIMESTAMP) 
        ORDER BY h.fetched_at DESC
    ) = 1
)

SELECT 
    *,
    date_diff('hour', reference_time, forecast_time) AS lead_hours,
    CASE 
        WHEN temperature_c <= 0.0 AND precipitation_mm > 0.0 THEN 1 
        ELSE 0 
    END AS is_freezing_precip,
    CASE 
        WHEN wind_gust_ms >= 15.0 AND precipitation_mm > 0.5 THEN 1 
        ELSE 0 
    END AS is_wind_gust_hazard,
    CASE 
        WHEN temperature_c BETWEEN -2.0 AND 2.0 AND relative_humidity_pct >= 90.0 THEN 1 
        ELSE 0 
    END AS is_near_freezing_high_humidity
FROM parsed_forecasts
