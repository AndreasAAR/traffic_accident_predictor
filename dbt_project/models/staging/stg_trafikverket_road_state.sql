{{ config(materialized='view') }}

WITH raw_snaps AS (
    SELECT
        TRY_CAST(snapshot_hour_utc AS TIMESTAMP)::DATE AS road_date,
        unnest(counties) AS c
    FROM read_json_auto('../data/trafikverket/trafikverket_road_state_*.json', union_by_name=true)
)

SELECT
    road_date,
    lpad(trim(c.county_code::VARCHAR), 2, '0') AS county_code,
    MIN(c.rwis_min_asphalt_temp_c::DOUBLE) AS tv_min_asphalt_temp_c,
    ROUND(AVG(c.rwis_mean_asphalt_minus_air_c::DOUBLE), 2) AS tv_asphalt_minus_air_c,
    ROUND(
        AVG(
            CASE
                WHEN COALESCE(c.rwis_station_count::DOUBLE, 0) > 0
                THEN c.rwis_subzero_asphalt_stations::DOUBLE / c.rwis_station_count::DOUBLE
                ELSE 0.0
            END
        ),
        4
    ) AS tv_subzero_asphalt_share,
    ROUND(MAX(c.rc_hazard_share::DOUBLE), 4) AS tv_rc_hazard_share,
    MAX(c.severe_roadworks_count::INTEGER) AS tv_severe_roadworks_count,
    MAX(c.scheduled_roadworks_10d::INTEGER) AS tv_scheduled_roadworks_10d
FROM raw_snaps
WHERE road_date IS NOT NULL
GROUP BY road_date, lpad(trim(c.county_code::VARCHAR), 2, '0')
