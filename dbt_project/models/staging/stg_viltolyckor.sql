{{ config(materialized='view') }}

WITH raw_vilt AS (
    SELECT 
        TRY_CAST(OlycksID AS BIGINT) AS accident_id,
        TRY_CAST(Datum AS TIMESTAMP) AS incident_timestamp,
        TRY_CAST(Datum AS DATE) AS incident_date,
        regexp_replace("Län", '([ ]+län|[ ]+ln|s[ ]+län)$', '', 'i') AS clean_county_name,
        "Län" AS raw_county_name,
        Kommun AS municipality_name,
        Viltslag AS animal_type,
        CASE 
            WHEN Viltslag = 'Älg' THEN 'moose'
            WHEN Viltslag = 'Rådjur' THEN 'roe_deer'
            WHEN Viltslag = 'Vildsvin' THEN 'wild_boar'
            WHEN Viltslag = 'Dovhjort' THEN 'fallow_deer'
            WHEN Viltslag = 'Kronhjort' THEN 'red_deer'
            ELSE 'other_wildlife'
        END AS animal_category,
        TRY_CAST(replace("Lat WGS84", ',', '.') AS DOUBLE) AS latitude,
        TRY_CAST(replace("Long WGS84", ',', '.') AS DOUBLE) AS longitude,
        "Vad har skett med viltet" AS wildlife_outcome
    FROM read_parquet('../data/viltolyckor/*.parquet')
    WHERE Datum IS NOT NULL
)

SELECT 
    v.accident_id,
    v.incident_timestamp,
    v.incident_date,
    c.county_code,
    COALESCE(c.county_name, v.clean_county_name) AS county_name,
    v.municipality_name,
    v.animal_type,
    v.animal_category,
    v.latitude,
    v.longitude,
    v.wildlife_outcome
FROM raw_vilt v
LEFT JOIN {{ ref('county_centroids') }} c
  ON lower(trim(v.clean_county_name)) = lower(trim(c.county_name))
