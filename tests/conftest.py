import pytest

from ingestion import db_logger


@pytest.fixture(autouse=True)
def isolated_fetch_log(tmp_path, monkeypatch):
    """
    Point the fetch log at a throwaway database for every test.

    Without this, fetcher tests write fake SUCCESS rows into data/ingestion_metadata.db,
    which makes the freshness checks (ingestion/source_registry.py) report stale data as fresh.
    """
    monkeypatch.setattr(db_logger, "DB_PATH", str(tmp_path / "test_ingestion_metadata.db"))
