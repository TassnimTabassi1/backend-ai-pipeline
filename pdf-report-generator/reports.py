"""Stage 4: the whole pipeline behind one function - query -> render -> store."""
import threading
from datetime import datetime, timezone
from pathlib import Path

from db import HERE, connect
from render import build_html, render_pdf
from report_data import get_report_data

REPORTS_DIR = HERE / "reports"

# Two clicks can arrive at the same moment, in two worker threads. The lock makes
# "check, then generate" one single step, so the second request waits and then finds the first report.
_lock = threading.Lock()


def to_json(row):
    """What the API returns: the record + a LINK to the file (never the file's bytes)."""
    return {
        "id": row["id"],
        "created_at": row["created_at"],
        "day": row["day"],
        "file": f"/reports/{row['id']}/file",
    }


def list_reports():
    with connect() as conn:
        return conn.execute("SELECT * FROM reports WHERE path != '' ORDER BY id DESC").fetchall()


def get_report(report_id):
    with connect() as conn:
        return conn.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()


def generate_report():
    """Runs the pipeline and returns the new reports row."""
    now = datetime.now(timezone.utc)
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO reports (path, created_at, day) VALUES ('', ?, ?)",
            (now.strftime("%Y-%m-%dT%H:%M:%SZ"), now.strftime("%Y-%m-%d")),
        )
        report_id = cur.lastrowid
    path = REPORTS_DIR / f"{report_id}.pdf"
    try:
        render_pdf(build_html(get_report_data(), now), path)  # query + render (the slow part)
    except Exception:
        with connect() as conn:  # no half-made reports in the table
            conn.execute("DELETE FROM reports WHERE id = ?", (report_id,))
        raise
    with connect() as conn:
        conn.execute("UPDATE reports SET path = ? WHERE id = ?", (str(path), report_id))
    return get_report(report_id)


def todays_report():
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM reports WHERE day = ? AND path != '' ORDER BY id DESC LIMIT 1", (today,)
        ).fetchone()
    return row if row and Path(row["path"]).exists() else None


def get_or_create_report(force=False):
    """Stage 5 - idempotency: same request twice -> one report. Returns (row, created)."""
    with _lock:
        if not force:
            existing = todays_report()
            if existing:
                return existing, False  # already generated today: reuse it, no new file
        return generate_report(), True
