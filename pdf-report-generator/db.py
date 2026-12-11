"""SQLite helpers: one file, report.db, next to this script."""
import sqlite3
from pathlib import Path

HERE = Path(__file__).resolve().parent
DB_PATH = HERE / "report.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS books (
    id     INTEGER PRIMARY KEY,
    title  TEXT NOT NULL,
    price  REAL NOT NULL,
    rating INTEGER NOT NULL,
    url    TEXT NOT NULL
);

-- Bookkeeping for generated PDFs: the file stays on disk, the database only stores its path.
CREATE TABLE IF NOT EXISTS reports (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    path       TEXT NOT NULL,
    created_at TEXT NOT NULL,  -- full UTC timestamp
    day        TEXT NOT NULL   -- YYYY-MM-DD (UTC), used by the once-per-day rule
);
"""


def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # rows behave like dicts: row["title"]
    conn.executescript(SCHEMA)
    return conn
