{{ config(materialized='view') }}

-- Summary dispatches unbundled and filtered from the unified articles staging layer
SELECT 
    parent_event_id,
    parent_event_name,
    event_type,
    event_timestamp,
    event_date,
    raw_county_name,
    clean_county_name,
    county_code,
    county_name,
    gps,
    latitude,
    longitude,
    url,
    article_title,
    article_preamble,
    body_text,
    author,
    published_timestamp,
    has_traffic_incident,
    has_injury,
    has_road_blockage,
    mentions_weather,
    viltolyckor_mentioned,
    extracted_roads,
    traffic_snippets
FROM {{ ref('stg_polisen_articles') }}
WHERE parent_event_name LIKE '%Sammanfattning%'
   OR event_type LIKE '%Sammanfattning%'
