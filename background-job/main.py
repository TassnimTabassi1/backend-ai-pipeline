"""A7 - Your first background job (FastAPI + Inngest)."""
import fastapi

app = fastapi.FastAPI(title="Report API")


@app.get("/health")
def health():
    return {"status": "ok"}
