"""SQLite storage for saved runs. (On Streamlit Cloud the file resets on restart.)"""
import json
import sqlite3
from datetime import datetime, timezone
import pandas as pd

DB_PATH = "carbonshift.db"


def _conn(path=DB_PATH):
    c = sqlite3.connect(path)
    c.execute("""CREATE TABLE IF NOT EXISTS runs_v2 (
        id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT, n_jobs INTEGER,
        baseline_kg REAL, optimised_kg REAL, saved_kg REAL, saved_pct REAL,
        method TEXT, source TEXT, capacity_kw REAL, details TEXT)""")
    return c


def save_run(result: dict, source: str = "", path=DB_PATH) -> int:
    with _conn(path) as c:
        cur = c.execute(
            "INSERT INTO runs_v2 (created_at,n_jobs,baseline_kg,optimised_kg,saved_kg,saved_pct,method,source,capacity_kw,details) "
            "VALUES (?,?,?,?,?,?,?,?,?,?)",
            (datetime.now(timezone.utc).isoformat(timespec="seconds"), len(result["rows"]),
             result["baseline_kg"], result["optimised_kg"], result["saved_kg"], result["saved_pct"],
             result.get("method", ""), source, result.get("capacity_kw"), json.dumps(result["rows"])))
        return cur.lastrowid


def list_runs(path=DB_PATH) -> pd.DataFrame:
    with _conn(path) as c:
        return pd.read_sql_query(
            "SELECT id,created_at,n_jobs,baseline_kg,optimised_kg,saved_kg,saved_pct,method,source,capacity_kw "
            "FROM runs_v2 ORDER BY id DESC", c)


def get_run_details(run_id: int, path=DB_PATH) -> pd.DataFrame:
    with _conn(path) as c:
        row = c.execute("SELECT details FROM runs_v2 WHERE id=?", (run_id,)).fetchone()
    return pd.DataFrame(json.loads(row[0])) if row else pd.DataFrame()


def delete_run(run_id: int, path=DB_PATH):
    with _conn(path) as c:
        c.execute("DELETE FROM runs_v2 WHERE id=?", (run_id,))


def clear_runs(path=DB_PATH):
    with _conn(path) as c:
        c.execute("DELETE FROM runs_v2")
