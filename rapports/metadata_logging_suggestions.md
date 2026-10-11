# Metadata Logging & Observability Architecture

As outlined in the roadmap, we need a robust system to track when data was last fetched, how many new rows were added, and if any errors occurred. This ensures that another agent, Airflow, or a monitoring dashboard can instantly query the health of our ingestion pipelines.

## Proposed "Database Log" Architecture

Instead of writing to complex external databases right now, we can implement a lightweight, local **SQLite Database** (`data/ingestion_metadata.db`). SQLite is built into Python, requires no daemon, and is perfectly queryable by any agent or tool using standard SQL.

### Schema Design (`fetch_logs` table)
Whenever a fetcher (like `polisen_fetcher.py` or `viltolyckor_fetcher.py`) runs, it will INSERT a record here:

| Column | Type | Description |
| :--- | :--- | :--- |
| `id` | INTEGER | Primary Key |
| `source_name` | TEXT | E.g., 'Polisen API', 'SMHI MetFcst', 'Viltolyckor' |
| `fetch_timestamp` | DATETIME | The exact UTC time the fetch completed |
| `status` | TEXT | 'SUCCESS' or 'FAILED' |
| `new_records_added`| INTEGER | Delta check: How many new records were appended? |
| `file_modified` | TEXT | The path to the file that was updated (e.g., `data/polisen/polisen_events_2026_10.json`) |
| `error_message` | TEXT | If 'FAILED', the stack trace or API error code |

### Dataset Configurations (`source_configs` table)
We can also have a config table that defines *how often* things should be fetched, which an agent or Airflow can query to know what to run next:

| Column | Type | Description |
| :--- | :--- | :--- |
| `source_name` | TEXT | 'Polisen API' |
| `cron_schedule` | TEXT | '0 10 * * *' (Every day at 10 AM) |
| `script_path` | TEXT | 'ingestion/polisen_fetcher.py' |
| `target_table` | TEXT | 'Iceberg/PostgreSQL table for Phase 3' |

---

## Agentic Monitoring (Observability)

By having this SQLite database, **another AI agent** (or an Airflow sensor) can do the following:

1. **Staleness Checks:** Run `SELECT * FROM fetch_logs WHERE source_name = 'Polisen API' ORDER BY fetch_timestamp DESC LIMIT 1`. If the latest timestamp is older than 24 hours, the agent can trigger an alert or manually run the script.
2. **Data Volume Anomalies:** The agent can query the average `new_records_added`. If Polisen normally adds 200 events a day, but suddenly adds 0 for three days, the agent can investigate the Polisen API for changes.
3. **Automated Retries:** If the agent queries the DB and sees `status = 'FAILED'`, it can read the `error_message` and either attempt to fix the fetcher script or rerun it.

## Next Step Implementation
I recommend creating a helper script `ingestion/logger.py` that contains a function `log_fetch(source, status, records, file)`. We can then import this into `polisen_fetcher.py` and `viltolyckor_fetcher.py` so they automatically write to the SQLite database at the end of their execution.
