{{ config(materialized='view') }}

WITH historical_vilt AS (
    SELECT
        county_code,
        EXTRACT(MONTH FROM incident_date)::INTEGER AS month,
        EXTRACT(YEAR FROM incident_date)::INTEGER AS incident_year,
        animal_category
    FROM {{ ref('stg_viltolyckor') }}
    WHERE EXTRACT(YEAR FROM incident_date) <= 2025
      AND county_code IS NOT NULL
      AND incident_date IS NOT NULL
),

monthly_agg AS (
    SELECT
        county_code,
        month,
        COUNT(DISTINCT incident_year) AS n_years,
        COUNT(*) AS total_crashes,
        COUNT(CASE WHEN animal_category = 'moose' THEN 1 END) AS moose_crashes
    FROM historical_vilt
    GROUP BY county_code, month
)

SELECT
    m.county_code,
    m.month,
    m.n_years,
    ROUND(
        (m.total_crashes::DOUBLE / (GREATEST(m.n_years, 1) * 30.4375))
        / GREATEST(COALESCE(v.total_active_vehicles, v.registered_passenger_cars)::DOUBLE / 10000.0, 1.0),
        4
    ) AS wildlife_daily_rate_per_10k_veh,
    ROUND(m.moose_crashes::DOUBLE / GREATEST(m.total_crashes, 1), 4) AS moose_crash_share
FROM monthly_agg m
LEFT JOIN {{ ref('stg_vehicle_exposure') }} v
  ON m.county_code = v.county_code
