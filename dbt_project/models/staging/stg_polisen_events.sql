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
            WHEN type = 'Trafikolycka' THEN 'traffic_accident'
            WHEN type = 'Trafikhinder' THEN 'traffic_hazard'
            WHEN type LIKE 'Sammanfattning%' THEN 'summary'
            ELSE 'other'
        END AS incident_category,
        location.name AS raw_location_name,
        regexp_replace(location.name, '([ ]+län|[ ]+ln)$', '', 'i') AS clean_location_name,
        TRY_CAST(split_part(location.gps, ',', 1) AS DOUBLE) AS latitude,
        TRY_CAST(split_part(location.gps, ',', 2) AS DOUBLE) AS longitude,
        url
    FROM read_json_auto('../data/polisen/polisen_events_*.json')
    QUALIFY ROW_NUMBER() OVER (PARTITION BY id::BIGINT ORDER BY TRY_CAST(regexp_replace(datetime, ' [+-][0-9]{2}:[0-9]{2}$', '') AS TIMESTAMP) DESC) = 1
)

SELECT 
    e.*,
    c.county_code,
    c.county_name
FROM raw_events e
LEFT JOIN {{ ref('county_centroids') }} c
  ON lower(trim(e.clean_location_name)) = lower(trim(c.county_name))
