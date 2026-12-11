# A8 — PDF report generator

Query the book data with SQL, render it into a real PDF report, and let the API generate the file and hand it out **by link**.

**Lane:** Python · FastAPI · SQLite (`sqlite3`, built in) · Playwright (headless Chromium)

## Setup

~~~bash
cd pdf-report-generator
pip install -r requirements.txt
python -m playwright install --with-deps chromium
uvicorn main:app --port 8000
~~~

Check: `curl -i http://localhost:8000/health` → `200 {"status":"ok"}`.
