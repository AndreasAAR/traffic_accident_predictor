{{ config(materialized='view') }}

WITH raw_vehicles AS (
    SELECT 
        county_code,
        registered_passenger_cars::BIGINT AS registered_passenger_cars,
        year::INTEGER AS statistics_year
    FROM read_json_auto('../data/trafikanalys/scb_vehicles_by_county.json')
)

SELECT 
    v.county_code,
    c.county_name,
    c.capital,
    v.registered_passenger_cars,
    ln(v.registered_passenger_cars) AS log_registered_vehicles,
    v.statistics_year
FROM raw_vehicles v
LEFT JOIN {{ ref('county_centroids') }} c
  ON v.county_code = c.county_code
