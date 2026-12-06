"""Deterministic generator for Swedish county calendar, commute solar, and VKT scaling signals.

Writes `data/calendar/swedish_calendar_county.parquet` covering 2025-01-01 through
2028-12-31 across all 21 Swedish counties using zero external APIs.
"""

from __future__ import annotations

import calendar
import datetime as dt
import math
import os
from typing import Dict, Iterable, List, Tuple

import pandas as pd

try:
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
except ImportError:  # pragma: no cover
    ZoneInfo = None  # type: ignore
    ZoneInfoNotFoundError = Exception  # type: ignore

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CENTROIDS_PATH = os.path.join(REPO_ROOT, "dbt_project", "seeds", "county_centroids.csv")
DEFAULT_OUTPUT_PATH = os.path.join(REPO_ROOT, "data", "calendar", "swedish_calendar_county.parquet")

# County-specific Sportlov ISO weeks (official Swedish regional schedule)
SPORTLOV_WEEK_BY_COUNTY: Dict[str, int] = {
    "06": 7,   # Jönköping
    "14": 7,   # Västra Götaland
    "03": 8,   # Uppsala
    "04": 8,   # Södermanland
    "05": 8,   # Östergötland
    "07": 8,   # Kronoberg
    "08": 8,   # Kalmar
    "10": 8,   # Blekinge
    "12": 8,   # Skåne
    "13": 8,   # Halland
    "18": 8,   # Örebro
    "01": 9,   # Stockholm
    "09": 9,   # Gotland
    "17": 9,   # Värmland
    "19": 9,   # Västmanland
    "20": 9,   # Dalarna
    "21": 9,   # Gävleborg
    "22": 10,  # Västernorrland
    "23": 10,  # Jämtland
    "24": 10,  # Västerbotten
    "25": 10,  # Norrbotten
}

# Ski destination and northern trunk-corridor counties
SKI_CORRIDOR_WEIGHTS: Dict[str, float] = {
    "20": 1.00,  # Dalarna (Sälen / Idre)
    "23": 1.00,  # Jämtland (Åre / Vemdalen)
    "17": 0.75,  # Värmland (Branäs / Trysil)
    "21": 0.55,  # Gävleborg (E4 / 83 / 84 transit)
    "03": 0.40,  # Uppsala (E4 northbound transit)
}

SPORTLOV_POP_SHARE: Dict[int, float] = {
    7: 0.65,
    8: 1.00,
    9: 0.90,
    10: 0.35,
}

# 15-minute interval midpoints (hours in Europe/Stockholm local time)
MORNING_COMMUTE_STEPS = [7.125 + 0.25 * i for i in range(8)]    # 07:00 - 09:00 (8 x 15m)
EVENING_COMMUTE_STEPS = [15.625 + 0.25 * i for i in range(10)]  # 15:30 - 18:00 (10 x 15m)


def easter_sunday(year: int) -> dt.date:
    """Compute Gregorian Easter Sunday using the Anonymous Gregorian algorithm."""
    a = year % 19
    b = year // 100
    c = year % 100
    d = b // 4
    e = b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4
    k = c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = ((h + l - 7 * m + 114) % 31) + 1
    return dt.date(year, month, day)


def _last_sunday_of_month(year: int, month: int) -> dt.date:
    last_day = calendar.monthrange(year, month)[1]
    d = dt.date(year, month, last_day)
    offset = (d.weekday() - 6) % 7  # Sunday == 6
    return d - dt.timedelta(days=offset)


def swedish_dst_dates(year: int) -> Tuple[dt.date, dt.date]:
    """Return (spring_dst_date, autumn_dst_date) for Sweden (last Sun of Mar / Oct)."""
    return _last_sunday_of_month(year, 3), _last_sunday_of_month(year, 10)


def stockholm_utc_offset_hours(d: dt.date) -> float:
    """Return Europe/Stockholm UTC offset in hours (1.0 CET or 2.0 CEST) for a date."""
    if ZoneInfo is not None:
        try:
            tz = ZoneInfo("Europe/Stockholm")
            noon_local = dt.datetime(d.year, d.month, d.day, 12, 0, tzinfo=tz)
            return noon_local.utcoffset().total_seconds() / 3600.0
        except (ZoneInfoNotFoundError, Exception):
            pass
    spring_dst, autumn_dst = swedish_dst_dates(d.year)
    return 2.0 if spring_dst <= d < autumn_dst else 1.0


def solar_elevation_deg(d: dt.date, local_hour: float, lat_deg: float, lon_deg: float) -> float:
    """Compute solar elevation angle (degrees) via Spencer's Fourier approximation."""
    utc_offset = stockholm_utc_offset_hours(d)
    doy = d.timetuple().tm_yday
    gamma = 2.0 * math.pi * (doy - 1 + (local_hour - utc_offset - 12.0) / 24.0) / 365.0

    # Equation of time (minutes)
    eqtime = 229.18 * (
        0.000075
        + 0.001868 * math.cos(gamma)
        - 0.032077 * math.sin(gamma)
        - 0.014615 * math.cos(2.0 * gamma)
        - 0.040849 * math.sin(2.0 * gamma)
    )
    # Solar declination (radians)
    decl = (
        0.006918
        - 0.399912 * math.cos(gamma)
        + 0.070257 * math.sin(gamma)
        - 0.006758 * math.cos(2.0 * gamma)
        + 0.000907 * math.sin(2.0 * gamma)
        - 0.002697 * math.cos(3.0 * gamma)
        + 0.001480 * math.sin(3.0 * gamma)
    )

    time_offset = eqtime + 4.0 * lon_deg - 60.0 * utc_offset
    true_solar_time_min = local_hour * 60.0 + time_offset
    hour_angle_rad = math.radians((true_solar_time_min / 4.0) - 180.0)
    lat_rad = math.radians(lat_deg)

    cos_zenith = (
        math.sin(lat_rad) * math.sin(decl)
        + math.cos(lat_rad) * math.cos(decl) * math.cos(hour_angle_rad)
    )
    cos_zenith = max(-1.0, min(1.0, cos_zenith))
    return 90.0 - math.degrees(math.acos(cos_zenith))


def compute_commute_solar_metrics(d: dt.date, lat_deg: float, lon_deg: float) -> Tuple[float, float, float, int]:
    """Return (morning_dark_share, evening_dark_share, commute_sun_glare_hours, is_dst_shift_window)."""
    morning_elevs = [solar_elevation_deg(d, h, lat_deg, lon_deg) for h in MORNING_COMMUTE_STEPS]
    evening_elevs = [solar_elevation_deg(d, h, lat_deg, lon_deg) for h in EVENING_COMMUTE_STEPS]

    morning_dark_share = round(sum(1 for e in morning_elevs if e < 0.0) / len(morning_elevs), 3)
    evening_dark_share = round(sum(1 for e in evening_elevs if e < 0.0) / len(evening_elevs), 3)
    glare_steps = sum(1 for e in (morning_elevs + evening_elevs) if 0.0 < e <= 5.0)
    commute_sun_glare_hours = round(glare_steps * 0.25, 2)

    spring_dst, autumn_dst = swedish_dst_dates(d.year)
    is_dst_shift = int(
        0 <= (d - spring_dst).days <= 4 or 0 <= (d - autumn_dst).days <= 4
    )
    return morning_dark_share, evening_dark_share, commute_sun_glare_hours, is_dst_shift


def midsummer_day(year: int) -> dt.date:
    """Swedish Midsommardagen: Saturday between June 20 and June 26."""
    for day in range(20, 27):
        d = dt.date(year, 6, day)
        if d.weekday() == 5:  # Saturday
            return d
    raise RuntimeError(f"Could not find Midsummer Day for {year}")


def all_saints_day(year: int) -> dt.date:
    """Swedish Alla helgons dag: Saturday between Oct 31 and Nov 6."""
    d = dt.date(year, 10, 31)
    offset = (5 - d.weekday()) % 7
    return d + dt.timedelta(days=offset)


def swedish_red_days_and_surges(year: int) -> Tuple[set[dt.date], set[dt.date]]:
    """Return (red_days, holiday_travel_surge_days) for a given year."""
    easter = easter_sunday(year)
    midsummer = midsummer_day(year)
    all_saints = all_saints_day(year)
    ascension = easter + dt.timedelta(days=39)

    red_days = {
        dt.date(year, 1, 1),                      # Nyårsdagen
        dt.date(year, 1, 6),                      # Trettondedag jul
        easter - dt.timedelta(days=2),            # Långfredagen
        easter,                                   # Påskdagen
        easter + dt.timedelta(days=1),            # Annandag påsk
        dt.date(year, 5, 1),                      # Första maj
        ascension,                                # Kristi himmelsfärdsdag
        dt.date(year, 6, 6),                      # Sveriges nationaldag
        midsummer - dt.timedelta(days=1),         # Midsommarafton
        midsummer,                                # Midsommardagen
        all_saints,                               # Alla helgons dag
        dt.date(year, 12, 24),                    # Julafton
        dt.date(year, 12, 25),                    # Juldagen
        dt.date(year, 12, 26),                    # Annandag jul
        dt.date(year, 12, 31),                    # Nyårsafton
    }

    surge_days = {
        easter - dt.timedelta(days=3),            # Skärtorsdagen (outbound)
        easter + dt.timedelta(days=1),            # Annandag påsk (return)
        ascension - dt.timedelta(days=1),         # Wed before Kristi himmelsfärd
        midsummer - dt.timedelta(days=2),         # Thu before Midsommar
        midsummer - dt.timedelta(days=1),         # Midsommarafton (AM outbound)
        midsummer + dt.timedelta(days=1),         # Sunday after Midsommar (return)
        all_saints - dt.timedelta(days=1),        # Friday of All Saints' weekend
        dt.date(year, 12, 22),                    # Pre-Christmas outbound
        dt.date(year, 12, 23),                    # Pre-Christmas outbound
    }
    return red_days, surge_days


def banking_payday(year: int, month: int) -> dt.date:
    """Swedish banking salary date: 25th, shifted back to Friday if on Sat/Sun."""
    d = dt.date(year, month, 25)
    if d.weekday() == 5:      # Saturday -> Friday 24th
        return d - dt.timedelta(days=1)
    if d.weekday() == 6:      # Sunday -> Friday 23rd
        return d - dt.timedelta(days=2)
    return d


def is_in_exact_payday_window(d: dt.date) -> int:
    """Return 1 from banking payday through following Sunday, capped at 3 days."""
    payday = banking_payday(d.year, d.month)
    delta = (d - payday).days
    days_through_sunday = 6 - payday.weekday()
    max_offset = min(2, days_through_sunday)
    return int(0 <= delta <= max_offset)


def build_swedish_calendar_df(
    centroids: Iterable[Dict[str, object]],
    start_date: dt.date = dt.date(2025, 1, 1),
    end_date: dt.date = dt.date(2028, 12, 31),
) -> pd.DataFrame:
    """Build deterministic county-date calendar, solar, school break, and VKT dataframe."""
    years_needed = range(start_date.year - 1, end_date.year + 2)
    all_red_days: set[dt.date] = set()
    all_surge_days: set[dt.date] = set()
    easter_by_year: Dict[int, dt.date] = {}

    for y in years_needed:
        reds, surges = swedish_red_days_and_surges(y)
        all_red_days.update(reds)
        all_surge_days.update(surges)
        easter_by_year[y] = easter_sunday(y)

    county_list = [
        (str(row["county_code"]).zfill(2), float(row["centroid_lat"]), float(row["centroid_lon"]))
        for row in centroids
    ]

    records: List[Dict[str, object]] = []
    cur = start_date
    while cur <= end_date:
        wd = cur.weekday()  # 0=Mon .. 6=Sun
        iso_year, iso_week, _ = cur.isocalendar()
        is_red = int(cur in all_red_days)
        is_klamdag = int(
            is_red == 0
            and (
                (wd == 0 and (cur + dt.timedelta(days=1)) in all_red_days)
                or (wd == 4 and (cur - dt.timedelta(days=1)) in all_red_days)
            )
        )
        is_surge = int(cur in all_surge_days)
        is_payday = is_in_exact_payday_window(cur)

        # Christmas / New Year break (Dec 22 - Jan 6) and Höstlov (ISO week 44)
        is_christmas_break = (cur.month == 12 and cur.day >= 22) or (cur.month == 1 and cur.day <= 6)
        is_hostlov = iso_week == 44

        # Easter ISO weeks: check closest relevant year (Easter can fall in March/April)
        easter = easter_by_year[cur.year]
        pre_easter_iso = easter.isocalendar()[:2]
        post_easter_iso = (easter + dt.timedelta(days=1)).isocalendar()[:2]
        is_pre_easter_week = (iso_year, iso_week) == pre_easter_iso
        is_post_easter_week = (iso_year, iso_week) == post_easter_iso

        # Base VKT multiplier shared across counties before ski-corridor inflow
        if wd < 4:
            base_vkt = 1.04
        elif wd == 4:
            base_vkt = 1.14
        elif wd == 5:
            base_vkt = 0.78
        else:
            base_vkt = 0.74

        if is_red == 1:
            base_vkt = 1.18 if is_surge == 1 else 0.68
        elif is_surge == 1:
            base_vkt = 1.20
        elif is_klamdag == 1:
            base_vkt = 0.85

        for county_code, lat_deg, lon_deg in county_list:
            m_dark, e_dark, glare_h, dst_shift = compute_commute_solar_metrics(cur, lat_deg, lon_deg)

            county_sportlov = SPORTLOV_WEEK_BY_COUNTY.get(county_code, 8)
            is_sportlov = iso_week == county_sportlov
            is_pasklov = is_pre_easter_week if county_code == "12" else is_post_easter_week
            is_school_break = int(is_sportlov or is_pasklov or is_hostlov or is_christmas_break)

            corridor_base = SKI_CORRIDOR_WEIGHTS.get(county_code, 0.0)
            ski_inflow = 0.0
            if corridor_base > 0.0:
                pop_w = 0.0
                if iso_week in SPORTLOV_POP_SHARE:
                    pop_w = SPORTLOV_POP_SHARE[iso_week]
                elif is_pre_easter_week or is_post_easter_week or is_christmas_break:
                    pop_w = 0.85
                if pop_w > 0.0:
                    changeover_boost = 1.25 if wd >= 3 else 1.0
                    ski_inflow = round(min(1.0, corridor_base * pop_w * changeover_boost), 3)

            vkt_mult = round(max(0.55, min(1.50, base_vkt + 0.25 * ski_inflow)), 3)

            records.append(
                {
                    "calendar_date": cur,
                    "county_code": county_code,
                    "morning_rush_dark_share": m_dark,
                    "evening_rush_dark_share": e_dark,
                    "commute_sun_glare_hours": glare_h,
                    "is_dst_shift_window": dst_shift,
                    "is_red_day": is_red,
                    "is_klamdag": is_klamdag,
                    "is_county_school_break": is_school_break,
                    "ski_transit_inflow_index": ski_inflow,
                    "is_holiday_travel_surge": is_surge,
                    "is_exact_payday_window": is_payday,
                    "calendar_vkt_multiplier": vkt_mult,
                }
            )
        cur += dt.timedelta(days=1)

    return pd.DataFrame(records)


def main(output_path: str = DEFAULT_OUTPUT_PATH) -> pd.DataFrame:
    centroids_df = pd.read_csv(CENTROIDS_PATH, dtype={"county_code": str})
    df = build_swedish_calendar_df(centroids_df.to_dict(orient="records"))
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    df.to_parquet(output_path, index=False)
    print(f"Generated {len(df)} county-day rows ({df['calendar_date'].min()} -> {df['calendar_date'].max()}) -> {output_path}")
    return df


if __name__ == "__main__":
    main()
