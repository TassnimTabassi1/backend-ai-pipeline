"""A8 - PDF report generator (FastAPI)."""
from fastapi import FastAPI

app = FastAPI(title="PDF report generator", description="Books report: SQL -> HTML -> PDF, served by link.")


@app.get("/health", summary="Health check")
def health():
    return {"status": "ok"}
