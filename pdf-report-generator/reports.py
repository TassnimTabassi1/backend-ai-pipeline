"""Stage 4: the whole pipeline behind one function - query -> render -> store."""
from datetime import datetime, timezone

from db import HERE, connect
from render import build_html, render_pdf
from report_data import get_report_data

REPORTS_DIR = HERE / "reports"


def to_json(row):
    """What the API returns: the record + a LINK to the file (never the file's bytes)."""
    return {
        "id": row["id"],
        "created_at": row["created_at"],
        "day": row["day"],
        "file": f"/reports/{row['id']}/file",
    }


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
