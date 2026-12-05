{{ config(materialized='view') }}

WITH monthly_means AS (
    SELECT 
        county_code,
        county_name,
        incident_month AS month,
        round(avg(total_casualties), 1) AS monthly_incident_mean,
        round(avg(total_casualties) / 30.4375, 3) AS daily_baseline_rate
    FROM {{ ref('stg_strada_monthly_accidents') }}
    GROUP BY county_code, county_name, incident_month
),

annual_totals AS (
    SELECT 
        county_code,
        sum(monthly_incident_mean) AS annual_incident_mean,
        sum(monthly_incident_mean) / 365.25 AS overall_daily_baseline
    FROM monthly_means
    GROUP BY county_code
)

SELECT 
    m.county_code,
    m.county_name,
    m.month,
    m.monthly_incident_mean,
    m.daily_baseline_rate,
    round(m.daily_baseline_rate / a.overall_daily_baseline, 3) AS seasonal_multiplier
FROM monthly_means m
JOIN annual_totals a ON m.county_code = a.county_code
ORDER BY m.county_code, m.month
