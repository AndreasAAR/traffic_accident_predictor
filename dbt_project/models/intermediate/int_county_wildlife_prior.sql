{{ config(materialized='view') }}

WITH historical_vilt AS (
    SELECT
        county_code,
        LEAST(weekofyear(incident_date)::INTEGER, 52) AS iso_week,
        EXTRACT(MONTH FROM incident_date)::INTEGER AS month,
        EXTRACT(YEAR FROM incident_date)::INTEGER AS incident_year,
        animal_category
    FROM {{ ref('stg_viltolyckor') }}
    WHERE EXTRACT(YEAR FROM incident_date) <= 2025
      AND county_code IS NOT NULL
      AND incident_date IS NOT NULL
),

county_week_spine AS (
    SELECT
        c.county_code,
        w.iso_week,
        LEAST(12, GREATEST(1, ((w.iso_week - 1) * 12 / 52)::INTEGER + 1)) AS approx_month
    FROM {{ ref('county_centroids') }} c
    CROSS JOIN (SELECT unnest(range(1, 53)) AS iso_week) w
),

weekly_agg AS (
    SELECT
        county_code,
        iso_week,
        COUNT(DISTINCT incident_year) AS n_years,
        COUNT(*) AS total_crashes,
        COUNT(CASE WHEN animal_category = 'moose' THEN 1 END) AS moose_crashes,
        COUNT(CASE WHEN animal_category = 'roe_deer' THEN 1 END) AS roe_deer_crashes,
        COUNT(CASE WHEN animal_category = 'wild_boar' THEN 1 END) AS wild_boar_crashes
    FROM historical_vilt
    GROUP BY county_code, iso_week
),

monthly_agg AS (
    SELECT
        county_code,
        month,
        COUNT(DISTINCT incident_year) AS n_years,
        COUNT(*) AS total_crashes,
        COUNT(CASE WHEN animal_category = 'moose' THEN 1 END) AS moose_crashes,
        COUNT(CASE WHEN animal_category = 'roe_deer' THEN 1 END) AS roe_deer_crashes,
        COUNT(CASE WHEN animal_category = 'wild_boar' THEN 1 END) AS wild_boar_crashes
    FROM historical_vilt
    GROUP BY county_code, month
)

SELECT
    s.county_code,
    s.iso_week,
    CASE
        WHEN COALESCE(w.total_crashes, 0) >= 5 THEN w.n_years
        ELSE COALESCE(m.n_years, 1)
    END AS n_years,
    ROUND(
        CASE
            WHEN COALESCE(w.total_crashes, 0) >= 5 THEN
                (w.total_crashes::DOUBLE / (GREATEST(w.n_years, 1) * 7.0))
            ELSE
                (COALESCE(m.total_crashes, 0)::DOUBLE / (GREATEST(COALESCE(m.n_years, 1), 1) * 30.4375))
        END
        / GREATEST(COALESCE(v.total_active_vehicles, v.registered_passenger_cars)::DOUBLE / 10000.0, 1.0),
        4
    ) AS wildlife_daily_rate_per_10k_veh,
    ROUND(
        CASE
            WHEN COALESCE(w.total_crashes, 0) >= 5 THEN w.moose_crashes::DOUBLE / GREATEST(w.total_crashes, 1)
            ELSE COALESCE(m.moose_crashes, 0)::DOUBLE / GREATEST(COALESCE(m.total_crashes, 1), 1)
        END,
        4
    ) AS moose_crash_share,
    ROUND(
        CASE
            WHEN COALESCE(w.total_crashes, 0) >= 5 THEN w.roe_deer_crashes::DOUBLE / GREATEST(w.total_crashes, 1)
            ELSE COALESCE(m.roe_deer_crashes, 0)::DOUBLE / GREATEST(COALESCE(m.total_crashes, 1), 1)
        END,
        4
    ) AS roe_deer_share,
    ROUND(
        CASE
            WHEN COALESCE(w.total_crashes, 0) >= 5 THEN w.wild_boar_crashes::DOUBLE / GREATEST(w.total_crashes, 1)
            ELSE COALESCE(m.wild_boar_crashes, 0)::DOUBLE / GREATEST(COALESCE(m.total_crashes, 1), 1)
        END,
        4
    ) AS wild_boar_share
FROM county_week_spine s
LEFT JOIN weekly_agg w
  ON s.county_code = w.county_code
 AND s.iso_week = w.iso_week
LEFT JOIN monthly_agg m
  ON s.county_code = m.county_code
 AND s.approx_month = m.month
LEFT JOIN {{ ref('stg_vehicle_exposure') }} v
  ON s.county_code = v.county_code
