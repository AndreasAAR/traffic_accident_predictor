{{ config(materialized='view') }}

SELECT
    calendar_date::DATE AS calendar_date,
    lpad(trim(county_code::VARCHAR), 2, '0') AS county_code,
    morning_rush_dark_share::DOUBLE AS morning_rush_dark_share,
    evening_rush_dark_share::DOUBLE AS evening_rush_dark_share,
    commute_sun_glare_hours::DOUBLE AS commute_sun_glare_hours,
    is_dst_shift_window::INTEGER AS is_dst_shift_window,
    is_red_day::INTEGER AS is_red_day,
    is_klamdag::INTEGER AS is_klamdag,
    is_county_school_break::INTEGER AS is_county_school_break,
    ski_transit_inflow_index::DOUBLE AS ski_transit_inflow_index,
    is_holiday_travel_surge::INTEGER AS is_holiday_travel_surge,
    is_exact_payday_window::INTEGER AS is_exact_payday_window,
    calendar_vkt_multiplier::DOUBLE AS calendar_vkt_multiplier
FROM read_parquet('../data/calendar/swedish_calendar_county.parquet')
