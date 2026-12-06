{{ config(materialized='view') }}

WITH raw_articles AS (
    SELECT 
        parent_event_id::BIGINT AS parent_event_id,
        parent_event_name,
        event_type,
        TRY_CAST(regexp_replace(event_datetime, ' [+-][0-9]{2}:[0-9]{2}$', '') AS TIMESTAMP) AS event_timestamp,
        TRY_CAST(event_date AS DATE) AS event_date,
        county_name AS raw_county_name,
        regexp_replace(county_name, '([ ]+län|[ ]+ln)$', '', 'i') AS clean_county_name,
        gps,
        TRY_CAST(split_part(gps, ',', 1) AS DOUBLE) AS latitude,
        TRY_CAST(split_part(gps, ',', 2) AS DOUBLE) AS longitude,
        url,
        title AS article_title,
        preamble AS article_preamble,
        body_text,
        author,
        TRY_CAST(published_datetime AS TIMESTAMP) AS published_timestamp,
        has_traffic_incident,
        has_injury,
        has_road_blockage,
        mentions_weather,
        viltolyckor_mentioned::INTEGER AS viltolyckor_mentioned,
        extracted_roads,
        traffic_snippets,
        vehicle_types,
        has_heavy_vehicle,
        has_vulnerable_road_user,
        is_multi_vehicle_type
    FROM read_json_auto('../data/polisen/polisen_articles_*.json', union_by_name=true)
    QUALIFY ROW_NUMBER() OVER (PARTITION BY parent_event_id::BIGINT ORDER BY TRY_CAST(regexp_replace(event_datetime, ' [+-][0-9]{2}:[0-9]{2}$', '') AS TIMESTAMP) DESC) = 1
)

SELECT 
    a.*,
    c.county_code,
    c.county_name
FROM raw_articles a
LEFT JOIN {{ ref('county_centroids') }} c
  ON lower(trim(a.clean_county_name)) = lower(trim(c.county_name))
