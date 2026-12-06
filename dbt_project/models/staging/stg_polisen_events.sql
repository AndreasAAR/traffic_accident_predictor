{{ config(materialized='view') }}

WITH raw_events AS (
    SELECT 
        id::BIGINT AS event_id,
        TRY_CAST(regexp_replace(datetime, ' [+-][0-9]{2}:[0-9]{2}$', '') AS TIMESTAMP) AS event_timestamp,
        TRY_CAST(regexp_replace(datetime, ' [+-][0-9]{2}:[0-9]{2}$', '') AS DATE) AS event_date,
        name AS event_name,
        summary AS event_summary,
        type AS raw_event_type,
        CASE 
            WHEN type LIKE 'Trafikolycka%' THEN 'traffic_accident'
            WHEN type = 'Trafikhinder' THEN 'traffic_hazard'
            WHEN type LIKE 'Sammanfattning%' THEN 'summary'
            ELSE 'other'
        END AS incident_category,
        location.name AS raw_location_name,
        rtrim(trim(regexp_replace(location.name, '([ ]+län|[ ]+ln)$', '', 'i')), 'sS') AS clean_location_name,
        TRY_CAST(split_part(location.gps, ',', 1) AS DOUBLE) AS latitude,
        TRY_CAST(split_part(location.gps, ',', 2) AS DOUBLE) AS longitude,
        url
    FROM read_json_auto('../data/polisen/polisen_events_*.json')
    QUALIFY ROW_NUMBER() OVER (PARTITION BY id::BIGINT ORDER BY TRY_CAST(regexp_replace(datetime, ' [+-][0-9]{2}:[0-9]{2}$', '') AS TIMESTAMP) DESC) = 1
),

name_matched AS (
    SELECT 
        e.*,
        c.county_code AS text_county_code,
        c.county_name AS text_county_name
    FROM raw_events e
    LEFT JOIN {{ ref('county_centroids') }} c
      ON lower(trim(e.clean_location_name)) = lower(trim(c.county_name))
),

gps_fallback AS (
    SELECT
        e.event_id,
        c.county_code AS gps_county_code,
        c.county_name AS gps_county_name
    FROM name_matched e
    CROSS JOIN {{ ref('county_centroids') }} c
    WHERE e.text_county_code IS NULL
      AND e.latitude IS NOT NULL
      AND e.longitude IS NOT NULL
    QUALIFY ROW_NUMBER() OVER (
        PARTITION BY e.event_id
        ORDER BY power(e.latitude - c.centroid_lat, 2) + power(e.longitude - c.centroid_lon, 2) ASC
    ) = 1
)

SELECT 
    m.event_id,
    m.event_timestamp,
    m.event_date,
    m.event_name,
    m.event_summary,
    m.raw_event_type,
    m.incident_category,
    m.raw_location_name,
    m.clean_location_name,
    m.latitude,
    m.longitude,
    m.url,
    COALESCE(m.text_county_code, g.gps_county_code) AS county_code,
    COALESCE(m.text_county_name, g.gps_county_name) AS county_name
FROM name_matched m
LEFT JOIN gps_fallback g
  ON m.event_id = g.event_id
