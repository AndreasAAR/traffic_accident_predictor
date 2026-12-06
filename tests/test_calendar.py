import datetime as dt

from scripts.build_swedish_calendar_seed import (
    banking_payday,
    build_swedish_calendar_df,
    compute_commute_solar_metrics,
    easter_sunday,
    midsummer_day,
)


SAMPLE_CENTROIDS = [
    {"county_code": "01", "centroid_lat": 59.3293, "centroid_lon": 18.0686},  # Stockholm (v.9)
    {"county_code": "12", "centroid_lat": 55.6049, "centroid_lon": 13.0038},  # Skåne (v.8)
    {"county_code": "14", "centroid_lat": 57.7089, "centroid_lon": 11.9746},  # Västra Götaland (v.7)
    {"county_code": "20", "centroid_lat": 60.6044, "centroid_lon": 15.6253},  # Dalarna (v.9, ski)
    {"county_code": "23", "centroid_lat": 63.1767, "centroid_lon": 14.6361},  # Jämtland (v.10, ski)
]


def test_swedish_holidays_and_klamdag():
    # 2026 Easter Sunday is April 5; Ascension Day is May 14; Friday May 15 is klämdag
    assert easter_sunday(2026) == dt.date(2026, 4, 5)
    assert midsummer_day(2026) == dt.date(2026, 6, 20)

    df = build_swedish_calendar_df(
        [{"county_code": "01", "centroid_lat": 59.3293, "centroid_lon": 18.0686}],
        start_date=dt.date(2026, 5, 13),
        end_date=dt.date(2026, 5, 16),
    ).set_index("calendar_date")

    assert df.loc[dt.date(2026, 5, 13), "is_holiday_travel_surge"] == 1  # Wed before Ascension
    assert df.loc[dt.date(2026, 5, 14), "is_red_day"] == 1               # Kristi himmelsfärd
    assert df.loc[dt.date(2026, 5, 15), "is_klamdag"] == 1               # Squeeze Friday
    assert df.loc[dt.date(2026, 5, 15), "is_red_day"] == 0


def test_banking_adjusted_payday_weekend():
    # Jan 25, 2026 is a Sunday -> Swedish payday shifts back to Friday Jan 23, 2026
    assert banking_payday(2026, 1) == dt.date(2026, 1, 23)
    # Jul 25, 2026 is a Saturday -> shifts back to Friday Jul 24, 2026
    assert banking_payday(2026, 7) == dt.date(2026, 7, 24)

    df = build_swedish_calendar_df(
        [{"county_code": "01", "centroid_lat": 59.3293, "centroid_lon": 18.0686}],
        start_date=dt.date(2026, 1, 22),
        end_date=dt.date(2026, 1, 26),
    ).set_index("calendar_date")

    assert df.loc[dt.date(2026, 1, 22), "is_exact_payday_window"] == 0
    assert df.loc[dt.date(2026, 1, 23), "is_exact_payday_window"] == 1
    assert df.loc[dt.date(2026, 1, 25), "is_exact_payday_window"] == 1
    assert df.loc[dt.date(2026, 1, 26), "is_exact_payday_window"] == 0


def test_county_specific_sportlov_and_ski_corridor():
    # 2026-02-11 is ISO week 7 (Västra Götaland), 2026-02-18 is week 8 (Skåne), 2026-02-25 is week 9 (Stockholm)
    df = build_swedish_calendar_df(
        SAMPLE_CENTROIDS,
        start_date=dt.date(2026, 2, 11),
        end_date=dt.date(2026, 2, 26),
    )

    w7 = df[df["calendar_date"] == dt.date(2026, 2, 11)].set_index("county_code")
    assert w7.loc["14", "is_county_school_break"] == 1
    assert w7.loc["12", "is_county_school_break"] == 0
    assert w7.loc["01", "is_county_school_break"] == 0

    w9 = df[df["calendar_date"] == dt.date(2026, 2, 25)].set_index("county_code")
    assert w9.loc["01", "is_county_school_break"] == 1
    assert w9.loc["14", "is_county_school_break"] == 0
    assert w9.loc["20", "ski_transit_inflow_index"] > 0.0
    assert w9.loc["23", "ski_transit_inflow_index"] > 0.0
    assert w9.loc["01", "ski_transit_inflow_index"] == 0.0


def test_commute_solar_darkness_and_glare():
    m_dec, e_dec, glare_dec, _ = compute_commute_solar_metrics(dt.date(2026, 12, 15), 59.3293, 18.0686)
    m_jun, e_jun, glare_jun, _ = compute_commute_solar_metrics(dt.date(2026, 6, 15), 59.3293, 18.0686)

    assert e_dec > e_jun
    assert m_dec > m_jun
    assert glare_dec >= 0.0
    assert glare_jun >= 0.0


def test_dst_shift_window():
    # Autumn 2026 DST ends Oct 25
    _, _, _, dst_before = compute_commute_solar_metrics(dt.date(2026, 10, 24), 59.3293, 18.0686)
    _, _, _, dst_day = compute_commute_solar_metrics(dt.date(2026, 10, 25), 59.3293, 18.0686)
    _, _, _, dst_after = compute_commute_solar_metrics(dt.date(2026, 10, 27), 59.3293, 18.0686)

    assert dst_before == 0
    assert dst_day == 1
    assert dst_after == 1


def test_calendar_vkt_multiplier_ordering():
    # Compare weekend Sunday (2026-10-18), weekday Tue (2026-10-20), and Friday All Saints surge (2026-10-30)
    df = build_swedish_calendar_df(
        [{"county_code": "01", "centroid_lat": 59.3293, "centroid_lon": 18.0686}],
        start_date=dt.date(2026, 10, 18),
        end_date=dt.date(2026, 10, 30),
    ).set_index("calendar_date")

    sun_vkt = df.loc[dt.date(2026, 10, 18), "calendar_vkt_multiplier"]
    tue_vkt = df.loc[dt.date(2026, 10, 20), "calendar_vkt_multiplier"]
    surge_vkt = df.loc[dt.date(2026, 10, 30), "calendar_vkt_multiplier"]

    assert sun_vkt < tue_vkt < surge_vkt
