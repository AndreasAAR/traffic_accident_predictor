{{ config(materialized='view') }}

SELECT
    TRY_CAST(county_code AS INTEGER) AS county_code_int,
    lpad(trim(county_code::VARCHAR), 2, '0') AS county_code,
    county_name,
    month::INTEGER AS month,
    avg_monthly_guest_nights::DOUBLE AS avg_monthly_guest_nights,
    guest_nights_per_1k_pop::DOUBLE AS guest_nights_per_1k_pop,
    tourism_seasonality_index::DOUBLE AS tourism_seasonality_index,
    bed_occupancy_pct::DOUBLE AS bed_occupancy_pct
FROM read_json_auto('../data/scb/county_monthly_tourism.json')
