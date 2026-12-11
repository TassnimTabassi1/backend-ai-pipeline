"""A8 - PDF report generator (FastAPI)."""
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse

from reports import generate_report, get_report, to_json

app = FastAPI(title="PDF report generator", description="Books report: SQL -> HTML -> PDF, served by link.")


def not_found(report_id):
    return JSONResponse(status_code=404, content={"error": f"Report {report_id} not found"})


@app.get("/health", summary="Health check")
def health():
    return {"status": "ok"}


# Plain "def" (not async): FastAPI runs it in a worker thread, which is what Playwright's sync API needs.
@app.post("/reports", status_code=201, summary="Generate a PDF report (takes a few seconds)")
def create_report():
    """Runs the whole pipeline inside the request: query -> render -> store. Returns the id and a file link."""
    row = generate_report()
    return JSONResponse(status_code=201, content=to_json(row))


@app.get("/reports/{report_id}", summary="One report record, with its file link")
def read_report(report_id: int):
    row = get_report(report_id)
    return to_json(row) if row else not_found(report_id)


@app.get("/reports/{report_id}/file", summary="Download the PDF (the only endpoint that moves the bytes)")
def download_report(report_id: int):
    row = get_report(report_id)
    if not row or not Path(row["path"]).exists():
        return not_found(report_id)
    return FileResponse(row["path"], media_type="application/pdf", filename=f"books-report-{report_id}.pdf")
