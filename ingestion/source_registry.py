"""
Source registry: reads the machine-readable ``data/<source>/metadata.json`` files and
answers "is this source due for a fetch?" and "is its data fresh enough?" using the
fetch history in ``data/ingestion_metadata.db``.

The JSON files are the single source of truth for freshness rules and schedules, so
scripts (and the planned pipeline runner) never need an agent to re-derive them.

Run ``python -m ingestion.source_registry`` for a status table.
"""
import os
import sys
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
import glob
import json
import sqlite3
import datetime

from ingestion import db_logger

REQUIRED_KEYS = ("source_id", "source_name", "script", "freshness", "schedule", "backfill")


def _validate(source, origin):
    for key in REQUIRED_KEYS:
        if key not in source:
            raise ValueError(f"{origin}: source is missing required key '{key}'")

    freshness = source["freshness"]
    for key in ("min_interval_hours", "max_age_hours"):
        if not isinstance(freshness.get(key), (int, float)):
            raise ValueError(f"{origin}: freshness.{key} must be a number")
    if freshness["max_age_hours"] < freshness["min_interval_hours"]:
        raise ValueError(
            f"{origin}: freshness.max_age_hours ({freshness['max_age_hours']}) must not be "
            f"shorter than min_interval_hours ({freshness['min_interval_hours']})"
        )


def load_sources(data_dir="data"):
    """Loads and validates every ``<data_dir>/*/metadata.json``. Returns {source_id: source}."""
    sources = {}
    for path in sorted(glob.glob(os.path.join(data_dir, "*", "metadata.json"))):
        with open(path, "r", encoding="utf-8") as f:
            content = json.load(f)
        for source in content.get("sources", []):
            _validate(source, path)
            if source["source_id"] in sources:
                raise ValueError(f"Duplicate source_id '{source['source_id']}' in {path}")
            sources[source["source_id"]] = source
    return sources


def last_success(source_name, db_path=None):
    """Timestamp (UTC) of the latest fully successful fetch, or None. PARTIAL/FAILED do not count."""
    db_path = db_path or db_logger.DB_PATH
    if not os.path.exists(db_path):
        return None
    conn = sqlite3.connect(db_path)
    try:
        row = conn.execute(
            "SELECT MAX(fetch_timestamp) FROM fetch_logs WHERE source_name = ? AND status = 'SUCCESS'",
            (source_name,),
        ).fetchone()
    except sqlite3.OperationalError:  # table not created yet
        return None
    finally:
        conn.close()
    if not row or row[0] is None:
        return None
    return datetime.datetime.fromisoformat(row[0])


def _age_hours(source, now, db_path):
    latest = last_success(source["source_name"], db_path)
    if latest is None:
        return None
    return (now - latest).total_seconds() / 3600.0


def is_due(source, now=None, db_path=None):
    """True if there was no success yet, or the last one is at least min_interval_hours old."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    age = _age_hours(source, now, db_path)
    return age is None or age >= source["freshness"]["min_interval_hours"]


def freshness_status(source, now=None, db_path=None):
    """'never' (no success yet), 'fresh' (within max_age_hours) or 'stale'."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    age = _age_hours(source, now, db_path)
    if age is None:
        return "never"
    return "fresh" if age <= source["freshness"]["max_age_hours"] else "stale"


def status_report(data_dir="data", db_path=None, now=None):
    """One row per source: freshness, whether it is due, and when it last succeeded."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    report = []
    for source_id, source in load_sources(data_dir).items():
        report.append({
            "source_id": source_id,
            "source_name": source["source_name"],
            "freshness": freshness_status(source, now, db_path),
            "due": is_due(source, now, db_path),
            "last_success": last_success(source["source_name"], db_path),
            "critical": source.get("critical", False),
        })
    return report


if __name__ == "__main__":
    rows = status_report()
    print(f"{'source_id':<22}{'freshness':<11}{'due':<7}{'last success (UTC)'}")
    for row in rows:
        last = row["last_success"].strftime("%Y-%m-%d %H:%M") if row["last_success"] else "-"
        print(f"{row['source_id']:<22}{row['freshness']:<11}{str(row['due']):<7}{last}")
