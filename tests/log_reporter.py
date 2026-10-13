"""
Helper utility to inspect recent test runs logged automatically to SQLite.
Usage: python -m tests.log_reporter
"""
import os
import sqlite3
import datetime

DB_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "data", "ingestion_metadata.db"))

def get_recent_runs(limit=10, db_path=DB_PATH):
    if not os.path.exists(db_path):
        return []
    conn = sqlite3.connect(db_path)
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, run_timestamp, total_tests, passed, failed, skipped, duration_seconds, exit_status, failed_node_ids
            FROM test_runs
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,)
        )
        columns = [col[0] for col in cursor.description]
        rows = [dict(zip(columns, row)) for row in cursor.fetchall()]
        return rows
    except sqlite3.OperationalError:
        return []
    finally:
        conn.close()

if __name__ == "__main__":
    runs = get_recent_runs()
    if not runs:
        print("No test runs found in database.")
    else:
        print(f"{'ID':<4} {'Timestamp (UTC)':<22} {'Total':<6} {'Passed':<7} {'Failed':<7} {'Duration':<10} {'Status':<8}")
        print("-" * 70)
        for r in runs:
            ts = r["run_timestamp"][:19].replace("T", " ")
            status = "PASSED" if r["exit_status"] == 0 else "FAILED"
            print(f"{r['id']:<4} {ts:<22} {r['total_tests']:<6} {r['passed']:<7} {r['failed']:<7} {r['duration_seconds']:<10.2f} {status:<8}")
