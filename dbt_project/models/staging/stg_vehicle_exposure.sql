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
),

raw_mileage AS (
    SELECT
        TRY_CAST(county_code AS INTEGER) AS county_code_int,
        car_km_per_yr::DOUBLE AS car_km_per_yr,
        truck_km_per_yr::DOUBLE AS truck_km_per_yr,
        bus_km_per_yr::DOUBLE AS bus_km_per_yr,
        mc_km_per_yr::DOUBLE AS mc_km_per_yr
    FROM read_json_auto('../data/trafikanalys/trafa_driven_mileage_by_county.json')
),

raw_crash_shares AS (
    SELECT
        TRY_CAST(county_code AS INTEGER) AS county_code_int,
        hist_car_crash_share::DOUBLE AS hist_car_crash_share,
        hist_truck_crash_share::DOUBLE AS hist_truck_crash_share,
        hist_vru_crash_share::DOUBLE AS hist_vru_crash_share,
        hist_severe_iss9_share::DOUBLE AS hist_severe_iss9_share
    FROM read_json_auto('../data/trafikanalys/county_historical_crash_shares.json')
),

raw_territorial AS (
    SELECT
        TRY_CAST(county_code AS INTEGER) AS county_code_int,
        state_road_daily_million_vkt::DOUBLE AS state_road_daily_million_vkt,
        state_road_heavy_truck_share::DOUBLE AS state_road_heavy_truck_share
    FROM read_json_auto('../data/trafikverket/county_territorial_vkt.json')
),

joined_exposure AS (
    SELECT
        c.county_code,
        c.county_name,
        c.capital,
        v.registered_passenger_cars,
        COALESCE(fm.total_active_vehicles, v.registered_passenger_cars) AS total_active_vehicles,
        COALESCE(fm.light_trucks, 0) + COALESCE(fm.heavy_trucks, 0) AS combined_trucks,
        COALESCE(fm.heavy_trucks, 0) AS heavy_trucks,
        COALESCE(fm.light_trucks, 0) AS light_trucks,
        COALESCE(fm.buses, 0) AS buses,
        COALESCE(fm.motorcycles_mopeds, 0) AS motorcycles_mopeds,
        COALESCE(fm.tractors, 0) AS tractors,
        p.population,
        (
            COALESCE(fm.passenger_cars, v.registered_passenger_cars) * COALESCE(dm.car_km_per_yr, 12000.0)
            + (COALESCE(fm.light_trucks, 0) + COALESCE(fm.heavy_trucks, 0)) * COALESCE(dm.truck_km_per_yr, 22000.0)
            + COALESCE(fm.buses, 0) * COALESCE(dm.bus_km_per_yr, 45000.0)
            + COALESCE(fm.motorcycles_mopeds, 0) * COALESCE(dm.mc_km_per_yr, 2500.0)
            + COALESCE(fm.tractors, 0) * 3000.0
        ) / 365.25 AS daily_vehicle_km,
        COALESCE(cs.hist_car_crash_share, 0.50) AS hist_car_crash_share,
        COALESCE(cs.hist_truck_crash_share, 0.05) AS hist_truck_crash_share,
        COALESCE(cs.hist_vru_crash_share, 0.35) AS hist_vru_crash_share,
        COALESCE(cs.hist_severe_iss9_share, 0.04) AS hist_severe_iss9_share,
        COALESCE(tv.state_road_daily_million_vkt, 0.0) AS state_road_daily_million_vkt,
        COALESCE(tv.state_road_heavy_truck_share, 0.08) AS state_road_heavy_truck_share,
        v.statistics_year
    FROM {{ ref('county_centroids') }} c
    LEFT JOIN raw_vehicles v ON c.county_code = v.county_code_int
    LEFT JOIN raw_fleet_mix fm ON c.county_code = fm.county_code_int
    LEFT JOIN raw_population p ON c.county_code = p.county_code_int
    LEFT JOIN raw_mileage dm ON c.county_code = dm.county_code_int
    LEFT JOIN raw_crash_shares cs ON c.county_code = cs.county_code_int
    LEFT JOIN raw_territorial tv ON c.county_code = tv.county_code_int
)

SELECT
    county_code,
    county_name,
    capital,
    registered_passenger_cars,
    total_active_vehicles,
    combined_trucks,
    heavy_trucks,
    light_trucks,
    buses,
    motorcycles_mopeds,
    tractors,
    population,
    ROUND(daily_vehicle_km / 1000000.0, 4) AS daily_million_vkt,
    ln(GREATEST(daily_vehicle_km, 1000.0)) AS log_daily_vkt,
    ln(GREATEST(daily_vehicle_km, 1000.0)) AS log_registered_vehicles,
    state_road_daily_million_vkt,
    state_road_heavy_truck_share,
    ROUND(state_road_daily_million_vkt / GREATEST(daily_vehicle_km / 1000000.0, 0.01), 4) AS territorial_vs_registered_vkt_ratio,
    ROUND(combined_trucks::DOUBLE / GREATEST(total_active_vehicles, 1), 5) AS truck_fleet_share,
    ROUND((heavy_trucks + buses)::DOUBLE / GREATEST(total_active_vehicles, 1), 5) AS heavy_freight_share,
    ROUND(motorcycles_mopeds::DOUBLE / GREATEST(total_active_vehicles, 1), 5) AS two_wheeler_share,
    ROUND(tractors::DOUBLE / GREATEST(total_active_vehicles, 1), 5) AS tractor_share,
    ROUND(total_active_vehicles::DOUBLE / GREATEST(COALESCE(population, registered_passenger_cars * 2), 1), 4) AS vehicles_per_capita,
    hist_car_crash_share,
    hist_truck_crash_share,
    hist_vru_crash_share,
    hist_severe_iss9_share,
    statistics_year
FROM joined_exposure
