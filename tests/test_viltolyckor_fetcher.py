import os
import duckdb
import pytest
from ingestion.viltolyckor_fetcher import convert_to_parquet

SAMPLE_VILT_CSV = """OlycksID;PersonID;Typ;Datum;Län;Kommun;Djur;Lat WGS84;Long WGS84;Lat RT90;Long RT90;Kön;Efterkall;Status;Märkning;Jaktledare;Trafikeftersök;Besiktning;Dött;Avlivat;Hittat ej;Skadat
101;201;Väg;2024-01-15 17:30;Stockholms län;Norrtälje;Rådjur;59,758;18,705;6628100;1700200;Handjur;Nej;Dött på platsen;;;;;Ja;;;
102;202;Väg;2024-01-16 06:45;Uppsala län;Enköping;Älg;59,635;17,077;6614200;1608900;Okänt;Ja;Avlivat av eftersöksjägare;;;;;Ja;Ja;;
"""

def test_convert_to_parquet(tmp_path):
    data_dir = tmp_path / "viltolyckor"
    data_dir.mkdir()
    csv_file = data_dir / "Radata_2024.csv"
    with open(csv_file, "w", encoding="latin-1") as f:
        f.write(SAMPLE_VILT_CSV)

    converted = convert_to_parquet(data_dir=str(data_dir))
    assert len(converted) == 1
    pq_path = converted[0]
    assert os.path.exists(pq_path)
    assert pq_path.endswith("radata_2024.parquet")

    # Verify rows in DuckDB
    con = duckdb.connect()
    try:
        clean_path = pq_path.replace("\\", "/")
        res = con.execute(f"SELECT count(*) FROM read_parquet('{clean_path}')").fetchone()[0]
        assert res == 2
        df = con.execute(f"SELECT OlycksID, Djur FROM read_parquet('{clean_path}')").fetchdf()
        assert list(df["OlycksID"]) == ["101", "102"]
        assert list(df["Djur"]) == ["Rådjur", "Älg"]
    finally:
        con.close()
