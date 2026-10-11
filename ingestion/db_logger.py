import os
import sqlite3
import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "ingestion_metadata.db")

def init_db():
    """Initializes the SQLite database and creates the fetch_logs table if it doesn't exist."""
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS fetch_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_name TEXT NOT NULL,
            fetch_timestamp DATETIME NOT NULL,
            status TEXT NOT NULL,
            new_records_added INTEGER,
            file_modified TEXT,
            error_message TEXT
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS source_configs (
            source_name TEXT PRIMARY KEY,
            cron_schedule TEXT,
            script_path TEXT,
            target_table TEXT
        )
    """)
    conn.commit()
    conn.close()

def log_fetch(source_name, status, new_records_added=0, file_modified=None, error_message=None):
    """
    Logs a fetch execution to the SQLite database.
    """
    init_db()
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    timestamp = datetime.datetime.now(datetime.timezone.utc).isoformat()
    cursor.execute("""
        INSERT INTO fetch_logs (source_name, fetch_timestamp, status, new_records_added, file_modified, error_message)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (source_name, timestamp, status, new_records_added, file_modified, error_message))
    conn.commit()
    conn.close()
