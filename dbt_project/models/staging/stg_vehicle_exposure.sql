{{ config(materialized='view') }}

WITH raw_vehicles AS (
    SELECT 
        TRY_CAST(county_code AS INTEGER) AS county_code_int,
        registered_passenger_cars::BIGINT AS registered_passenger_cars,
        year::INTEGER AS statistics_year
    FROM read_json_auto('../data/trafikanalys/scb_vehicles_by_county.json')
),

raw_fleet_mix AS (
    SELECT
        TRY_CAST(county_code AS INTEGER) AS county_code_int,
        passenger_cars::BIGINT AS passenger_cars,
        light_trucks::BIGINT AS light_trucks,
        heavy_trucks::BIGINT AS heavy_trucks,
        buses::BIGINT AS buses,
        motorcycles_mopeds::BIGINT AS motorcycles_mopeds,
        tractors::BIGINT AS tractors,
        total_active_vehicles::BIGINT AS total_active_vehicles
    FROM read_json_auto('../data/trafikanalys/scb_fleet_mix_by_county.json')
),

raw_population AS (
    SELECT
        TRY_CAST(county_code AS INTEGER) AS county_code_int,
        population::BIGINT AS population
    FROM read_json_auto('../data/scb/scb_population_by_county.json')
)

SELECT 
    c.county_code,
    c.county_name,
    c.capital,
    v.registered_passenger_cars,
    COALESCE(fm.total_active_vehicles, v.registered_passenger_cars) AS total_active_vehicles,
    COALESCE(fm.heavy_trucks, 0) AS heavy_trucks,
    COALESCE(fm.light_trucks, 0) AS light_trucks,
    COALESCE(fm.buses, 0) AS buses,
    COALESCE(fm.motorcycles_mopeds, 0) AS motorcycles_mopeds,
    COALESCE(fm.tractors, 0) AS tractors,
    p.population,
    ln(COALESCE(fm.total_active_vehicles, v.registered_passenger_cars)) AS log_registered_vehicles,
    ROUND((COALESCE(fm.heavy_trucks, 0) + COALESCE(fm.buses, 0))::DOUBLE / GREATEST(COALESCE(fm.total_active_vehicles, v.registered_passenger_cars), 1), 5) AS heavy_freight_share,
    ROUND(COALESCE(fm.motorcycles_mopeds, 0)::DOUBLE / GREATEST(COALESCE(fm.total_active_vehicles, v.registered_passenger_cars), 1), 5) AS two_wheeler_share,
    ROUND(COALESCE(fm.tractors, 0)::DOUBLE / GREATEST(COALESCE(fm.total_active_vehicles, v.registered_passenger_cars), 1), 5) AS tractor_share,
    ROUND(COALESCE(fm.total_active_vehicles, v.registered_passenger_cars)::DOUBLE / GREATEST(COALESCE(p.population, v.registered_passenger_cars * 2), 1), 4) AS vehicles_per_capita,
    v.statistics_year
FROM {{ ref('county_centroids') }} c
LEFT JOIN raw_vehicles v ON c.county_code = v.county_code_int
LEFT JOIN raw_fleet_mix fm ON c.county_code = fm.county_code_int
LEFT JOIN raw_population p ON c.county_code = p.county_code_int
