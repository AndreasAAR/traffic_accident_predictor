{{ config(materialized='table') }}

WITH monthly_series AS (
    SELECT 
        s.county_code,
        s.county_name,
        s.capital,
        s.police_region,
        s.incident_year,
        s.incident_month,
        s.year_month,
        s.severe_injuries,
        s.moderate_injuries,
        s.light_injuries,
        s.total_casualties,
        b.monthly_incident_mean AS baseline_monthly_mean,
        b.daily_baseline_rate,
        b.seasonal_multiplier,
        v.registered_passenger_cars,
        
        -- Historical Baseline Deviation (%)
        round((s.total_casualties - b.monthly_incident_mean) / nullif(b.monthly_incident_mean, 0.0) * 100.0, 1) AS vs_historical_baseline_pct,

        -- Prior Year Comparison (YoY 12-month lag)
        LAG(s.total_casualties, 12) OVER (
            PARTITION BY s.county_code 
            ORDER BY s.incident_year, s.incident_month
        ) AS prior_year_same_month_casualties,

        -- Rolling 12-Month Trailing Casualty Sum
        sum(s.total_casualties) OVER (
            PARTITION BY s.county_code 
            ORDER BY s.incident_year, s.incident_month 
            ROWS BETWEEN 11 PRECEDING AND CURRENT ROW
        ) AS rolling_12m_casualties
    FROM {{ ref('stg_strada_monthly_accidents') }} s
    LEFT JOIN {{ ref('int_county_monthly_baseline') }} b
      ON s.county_code = b.county_code
     AND s.incident_month = b.month
    LEFT JOIN {{ ref('stg_vehicle_exposure') }} v
      ON s.county_code = v.county_code
)

SELECT 
    *,
    -- YoY Growth Rate (%)
    round(
        (total_casualties - prior_year_same_month_casualties) / nullif(prior_year_same_month_casualties, 0.0) * 100.0, 
        1
    ) AS yoy_change_pct,

    -- Exposure Normalized Rate (Casualties per 10,000 Registered Cars)
    round(
        total_casualties / nullif(registered_passenger_cars / 10000.0, 0.0), 
        2
    ) AS casualties_per_10k_vehicles
FROM monthly_series
ORDER BY incident_year DESC, incident_month DESC, county_code ASC
