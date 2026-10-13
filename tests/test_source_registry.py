import json
import sqlite3
import datetime
import pytest

from ingestion import db_logger
from ingestion.source_registry import (
    load_sources,
    last_success,
    is_due,
    freshness_status,
    status_report,
)

UTC = datetime.timezone.utc
NOW = datetime.datetime(2026, 10, 13, 12, 0, tzinfo=UTC)


def make_source(**overrides):
    source = {
        "source_id": "demo",
        "source_name": "Demo Source",
        "script": "ingestion/demo_fetcher.py",
        "freshness": {"min_interval_hours": 3, "max_age_hours": 12},
        "schedule": {"enabled": True, "interval_hours": 3, "cron": "0 */3 * * *"},
        "backfill": {"possible": False, "window": None, "notes": "forecast only"},
    }
    source.update(overrides)
    return source


def write_metadata(data_dir, folder, sources):
    path = data_dir / folder
    path.mkdir(parents=True, exist_ok=True)
    (path / "metadata.json").write_text(json.dumps({"sources": sources}), encoding="utf-8")


@pytest.fixture
def db(tmp_path, monkeypatch):
    """A temporary fetch_logs database with the real schema."""
    db_path = str(tmp_path / "meta.db")
    monkeypatch.setattr(db_logger, "DB_PATH", db_path)
    db_logger.init_db()
    return db_path


def add_log(db_path, source_name, hours_ago, status="SUCCESS"):
    ts = (NOW - datetime.timedelta(hours=hours_ago)).isoformat()
    conn = sqlite3.connect(db_path)
    conn.execute(
        "INSERT INTO fetch_logs (source_name, fetch_timestamp, status, new_records_added) VALUES (?, ?, ?, 0)",
        (source_name, ts, status),
    )
    conn.commit()
    conn.close()


# ---------- loading ----------

def test_load_sources_reads_every_metadata_json(tmp_path):
    write_metadata(tmp_path, "a", [make_source(source_id="one", source_name="One")])
    write_metadata(tmp_path, "b", [make_source(source_id="two", source_name="Two")])

    sources = load_sources(str(tmp_path))

    assert set(sources) == {"one", "two"}
    assert sources["one"]["source_name"] == "One"


def test_load_sources_rejects_missing_required_key(tmp_path):
    broken = make_source()
    del broken["freshness"]
    write_metadata(tmp_path, "a", [broken])

    with pytest.raises(ValueError, match="freshness"):
        load_sources(str(tmp_path))


def test_load_sources_rejects_max_age_shorter_than_min_interval(tmp_path):
    bad = make_source(freshness={"min_interval_hours": 24, "max_age_hours": 6})
    write_metadata(tmp_path, "a", [bad])

    with pytest.raises(ValueError, match="max_age_hours"):
        load_sources(str(tmp_path))


def test_load_sources_rejects_duplicate_source_id(tmp_path):
    write_metadata(tmp_path, "a", [make_source()])
    write_metadata(tmp_path, "b", [make_source()])

    with pytest.raises(ValueError, match="Duplicate"):
        load_sources(str(tmp_path))


def test_load_sources_ignores_folders_without_metadata_json(tmp_path):
    (tmp_path / "empty_folder").mkdir()
    write_metadata(tmp_path, "a", [make_source()])

    assert set(load_sources(str(tmp_path))) == {"demo"}


# ---------- last success ----------

def test_last_success_is_none_without_logs(db):
    assert last_success("Demo Source") is None


def test_last_success_ignores_failed_and_partial_runs(db):
    add_log(db, "Demo Source", hours_ago=10, status="SUCCESS")
    add_log(db, "Demo Source", hours_ago=1, status="FAILED")
    add_log(db, "Demo Source", hours_ago=2, status="PARTIAL")

    assert last_success("Demo Source") == NOW - datetime.timedelta(hours=10)


def test_last_success_only_looks_at_the_named_source(db):
    add_log(db, "Other Source", hours_ago=1)

    assert last_success("Demo Source") is None


# ---------- due / freshness ----------

def test_is_due_when_never_fetched(db):
    assert is_due(make_source(), now=NOW) is True


def test_is_not_due_inside_min_interval(db):
    add_log(db, "Demo Source", hours_ago=2)

    assert is_due(make_source(), now=NOW) is False


def test_is_due_once_min_interval_has_passed(db):
    add_log(db, "Demo Source", hours_ago=3)

    assert is_due(make_source(), now=NOW) is True


def test_failed_run_does_not_reset_the_due_clock(db):
    add_log(db, "Demo Source", hours_ago=20, status="SUCCESS")
    add_log(db, "Demo Source", hours_ago=0.5, status="FAILED")

    assert is_due(make_source(), now=NOW) is True


def test_freshness_status_never(db):
    assert freshness_status(make_source(), now=NOW) == "never"


def test_freshness_status_fresh_and_stale(db):
    add_log(db, "Demo Source", hours_ago=11)
    assert freshness_status(make_source(), now=NOW) == "fresh"

    add_log(db, "Other", hours_ago=0)  # unrelated rows must not matter
    conn = sqlite3.connect(db)
    conn.execute("DELETE FROM fetch_logs WHERE source_name = 'Demo Source'")
    conn.commit()
    conn.close()
    add_log(db, "Demo Source", hours_ago=13)
    assert freshness_status(make_source(), now=NOW) == "stale"


# ---------- report ----------

def test_status_report_summarises_every_source(tmp_path, db):
    write_metadata(tmp_path, "a", [
        make_source(source_id="fresh_one", source_name="Fresh One"),
        make_source(source_id="never_one", source_name="Never One"),
    ])
    add_log(db, "Fresh One", hours_ago=1)

    report = {row["source_id"]: row for row in status_report(str(tmp_path), now=NOW)}

    assert report["fresh_one"]["freshness"] == "fresh"
    assert report["fresh_one"]["due"] is False
    assert report["never_one"]["freshness"] == "never"
    assert report["never_one"]["due"] is True
