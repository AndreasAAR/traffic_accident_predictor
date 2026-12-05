{{ config(materialized='view') }}

WITH raw_strada AS (
    SELECT 
        county_code::BIGINT AS county_code,
        county_name,
        year::INTEGER AS incident_year,
        month::INTEGER AS incident_month,
        year_month,
        severe_injuries::DOUBLE AS severe_injuries,
        moderate_injuries::DOUBLE AS moderate_injuries,
        light_injuries::DOUBLE AS light_injuries,
        total_casualties::DOUBLE AS total_casualties
    FROM read_parquet('../data/trafikanalys/strada_monthly_accidents.parquet')
)

SELECT 
    s.*,
    c.capital,
    c.police_region
FROM raw_strada s
LEFT JOIN {{ ref('county_centroids') }} c
  ON s.county_code = c.county_code
