import os
import time
import json
import sqlite3
import datetime
import pytest

from ingestion import db_logger

DB_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "data", "ingestion_metadata.db"))


@pytest.fixture(autouse=True)
def isolated_fetch_log(tmp_path, monkeypatch):
    """
    Point the fetch log at a throwaway database for each individual unit test.
    Without this, fetcher tests write mock SUCCESS rows into data/ingestion_metadata.db,
    which makes the freshness checks report stale data as fresh.
    """
    monkeypatch.setattr(db_logger, "DB_PATH", str(tmp_path / "test_ingestion_metadata.db"))


def init_test_runs_table(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS test_runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_timestamp DATETIME NOT NULL,
            total_tests INTEGER NOT NULL,
            passed INTEGER NOT NULL,
            failed INTEGER NOT NULL,
            skipped INTEGER NOT NULL,
            duration_seconds REAL NOT NULL,
            exit_status INTEGER NOT NULL,
            failed_node_ids TEXT
        )
    """)
    conn.commit()


def pytest_sessionfinish(session, exitstatus):
    """
    Automatically logs test run summary metrics to SQLite (test_runs table in
    data/ingestion_metadata.db) upon test session completion.
    Replaces static text-based test logs with an automated, queryable audit trail.
    """
    reporter = session.config.pluginmanager.get_plugin("terminalreporter")
    if not reporter:
        return

    passed = len(reporter.stats.get("passed", []))
    failed = len(reporter.stats.get("failed", []))
    skipped = len(reporter.stats.get("skipped", []))
    errors = len(reporter.stats.get("error", []))
    total = passed + failed + skipped + errors

    session_start = getattr(reporter, "_sessionstarttime", time.time())
    duration = round(time.time() - session_start, 3)

    failed_reports = reporter.stats.get("failed", [])
    failed_node_ids = json.dumps([r.nodeid for r in failed_reports if hasattr(r, "nodeid")])

    try:
        os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
        conn = sqlite3.connect(DB_PATH)
        init_test_runs_table(conn)
        now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
        conn.execute(
            """
            INSERT INTO test_runs (
                run_timestamp, total_tests, passed, failed, skipped,
                duration_seconds, exit_status, failed_node_ids
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (now_iso, total, passed, failed + errors, skipped, duration, exitstatus, failed_node_ids),
        )
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"Warning: Could not record test run to {DB_PATH}: {e}")
