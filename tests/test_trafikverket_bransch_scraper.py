import io
import json
from unittest.mock import MagicMock

import openpyxl

from ingestion.trafikverket_bransch_scraper import (
    FALLBACK_XLSX_URL,
    _load_name_lookup,
    discover_latest_xlsx_url,
    fetch_and_save_territorial_vkt,
    parse_territorial_vkt_workbook,
)


def _build_mock_ta_workbook_bytes() -> bytes:
    wb = openpyxl.Workbook()
    ws_intro = wb.active
    ws_intro.title = "Inledning"
    ws_24 = wb.create_sheet("TA 2024")
    ws_24.append(["Old year"])
    ws = wb.create_sheet("TA 2025")
    ws.append(["Trafikarbetet (TA) på statliga vägnätet under år 2025"])
    ws.append(["Län", "Trafikarbete samtliga fordon", "Trafikarbete tunga fordon"])

    lookup = _load_name_lookup()
    for info in sorted(lookup.values(), key=lambda x: x["county_name"]):
        total = 8535.73 if info["county_code"] == "01" else 2000.0
        heavy = 582.11 if info["county_code"] == "01" else 200.0
        ws.append([info["county_name"], total, heavy, None])
    ws.append(["Totalt", 50000.0, 4500.0, None])

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_discover_latest_xlsx_url():
    html = '<a href="/contentassets/abc123/trafikarbetet-pa-statliga-vagnatet-under-aren-2010---2026.xlsx">XLSX</a>'
    url = discover_latest_xlsx_url(html)
    assert url == "https://bransch.trafikverket.se/contentassets/abc123/trafikarbetet-pa-statliga-vagnatet-under-aren-2010---2026.xlsx"
    assert discover_latest_xlsx_url("<html>no match</html>") == FALLBACK_XLSX_URL


def test_parse_territorial_vkt_workbook_picks_latest_year():
    xlsx_bytes = _build_mock_ta_workbook_bytes()
    lookup = _load_name_lookup()
    rows = parse_territorial_vkt_workbook(xlsx_bytes, lookup)

    assert len(rows) == 21
    sthlm = [r for r in rows if r["county_code"] == "01"][0]
    assert sthlm["year"] == 2025
    assert sthlm["state_road_annual_million_vkt"] == 8535.73
    assert round(sthlm["state_road_heavy_truck_share"], 4) == round(582.11 / 8535.73, 4)


def test_fetch_and_save_territorial_vkt_mocked(tmp_path):
    xlsx_bytes = _build_mock_ta_workbook_bytes()
    page_resp = MagicMock(
        status_code=200,
        text='<a href="/contentassets/xyz/trafikarbetet-pa-statliga-vagnatet-2025.xlsx">dl</a>',
    )
    xlsx_resp = MagicMock(status_code=200, content=xlsx_bytes)
    mock_session = MagicMock()
    mock_session.get.side_effect = [page_resp, xlsx_resp]

    out_path = tmp_path / "county_territorial_vkt.json"
    fetch_and_save_territorial_vkt(output_path=str(out_path), session=mock_session, log_to_db=False)
    with open(out_path, "r", encoding="utf-8") as f:
        saved = json.load(f)
    assert len(saved) == 21
    assert saved[0]["county_code"] == "01"
