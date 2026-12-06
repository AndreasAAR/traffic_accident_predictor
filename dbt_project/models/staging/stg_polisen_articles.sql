{{ config(materialized='view') }}

WITH raw_articles AS (
    SELECT 
        parent_event_id::BIGINT AS parent_event_id,
        parent_event_name,
        event_type,
        TRY_CAST(regexp_replace(event_datetime, ' [+-][0-9]{2}:[0-9]{2}$', '') AS TIMESTAMP) AS event_timestamp,
        TRY_CAST(event_date AS DATE) AS event_date,
        county_name AS raw_county_name,
        rtrim(trim(regexp_replace(county_name, '([ ]+län|[ ]+ln)$', '', 'i')), 'sS') AS clean_county_name,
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
),

name_matched AS (
    SELECT 
        a.*,
        c.county_code AS text_county_code,
        c.county_name AS text_county_name
    FROM raw_articles a
    LEFT JOIN {{ ref('county_centroids') }} c
      ON lower(trim(a.clean_county_name)) = lower(trim(c.county_name))
),

gps_fallback AS (
    SELECT
        a.parent_event_id,
        c.county_code AS gps_county_code,
        c.county_name AS gps_county_name
    FROM name_matched a
    CROSS JOIN {{ ref('county_centroids') }} c
    WHERE a.text_county_code IS NULL
      AND a.latitude IS NOT NULL
      AND a.longitude IS NOT NULL
    QUALIFY ROW_NUMBER() OVER (
        PARTITION BY a.parent_event_id
        ORDER BY power(a.latitude - c.centroid_lat, 2) + power(a.longitude - c.centroid_lon, 2) ASC
    ) = 1
)

SELECT 
    m.parent_event_id,
    m.parent_event_name,
    m.event_type,
    m.event_timestamp,
    m.event_date,
    m.raw_county_name,
    m.clean_county_name,
    m.gps,
    m.latitude,
    m.longitude,
    m.url,
    m.article_title,
    m.article_preamble,
    m.body_text,
    m.author,
    m.published_timestamp,
    m.has_traffic_incident,
    m.has_injury,
    m.has_road_blockage,
    m.mentions_weather,
    m.viltolyckor_mentioned,
    m.extracted_roads,
    m.traffic_snippets,
    m.vehicle_types,
    m.has_heavy_vehicle,
    m.has_vulnerable_road_user,
    m.is_multi_vehicle_type,
    COALESCE(m.text_county_code, g.gps_county_code) AS county_code,
    COALESCE(m.text_county_name, g.gps_county_name) AS county_name
FROM name_matched m
LEFT JOIN gps_fallback g
  ON m.parent_event_id = g.parent_event_id
