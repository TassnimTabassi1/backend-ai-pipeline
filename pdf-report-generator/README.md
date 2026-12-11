# A8 — PDF report generator

Query the book data with SQL, render it into a real PDF report, and let the API generate the file and hand it out **by link**.

**Lane:** Python · FastAPI · SQLite (`sqlite3`, built in) · Playwright (headless Chromium)
**Dataset:** **Option B, the bookstore**: the 60 validated books my A9 scraper collected from books.toscrape.com (`../scraper/output/books.json`).

## Run it

~~~bash
cd pdf-report-generator
pip install -r requirements.txt
python -m playwright install --with-deps chromium   # headless Chromium for the PDF printing (~1 min)
python seed.py                                      # creates report.db with the 60 books (safe to run twice)
uvicorn main:app --port 8000                        # API on http://localhost:8000 (docs: /docs)
~~~

Then:

~~~bash
time curl -i -X POST http://localhost:8000/reports           # 201 + {"id": 1, "file": "/reports/1/file"} after a short pause
curl -o my-report.pdf http://localhost:8000/reports/1/file   # download the PDF
~~~

`reports/` (the PDFs) and `report.db` are git-ignored: generated artifacts do not belong in Git, `seed.py` is their recipe.

## The pipeline

| Move | What it does | Where |
|---|---|---|
| **Query** | SQL aggregation turns 60 rows into a few numbers | `report_data.py` |
| **Render** | HTML template → A4 PDF printed by headless Chromium (Playwright) | `render.py` |
| **Store** | the PDF is saved to `reports/<id>.pdf`; the database only stores its **path** | `reports.py` |
| **Serve** | the client downloads it **by link**: `GET /reports/<id>/file` | `main.py` |

| Endpoint | Result |
|---|---|
| `GET /health` | `200 {"status":"ok"}` |
| `POST /reports` | `201` + `{"id", "created_at", "day", "file"}` (new report) · `200` + the same fields (already generated today) · body `{"force": true}` = always a new one |
| `GET /reports` | all reports, newest first, with their links (extra) |
| `GET /reports/<id>` | the record + its file link · unknown id → `404` |
| `GET /reports/<id>/file` | the PDF itself (`application/pdf`, file name `books-report-<day>-<id>.pdf`) · unknown id → `404` |

JSON responses only ever carry the **link**; only the `/file` endpoint moves the bytes (**store and link**).

## The aggregation SQL

~~~sql
-- total number of books
SELECT COUNT(*) AS total_books FROM books;
-- average price
SELECT ROUND(AVG(price), 2) AS average_price FROM books;
-- top 5 most expensive books
SELECT title, price, rating FROM books ORDER BY price DESC LIMIT 5;
-- number of books per star rating
SELECT rating, COUNT(*) AS books FROM books GROUP BY rating ORDER BY rating DESC;
~~~

Result on my data (`python report_data.py`): **60 books**, **average price £35.00**, most expensive *Slow States of Collapse: Poems* (£57.31), ratings 5★ 14 · 4★ 10 · 3★ 13 · 2★ 8 · 1★ 15 (= 60 ✔).

## The PDF

3 pages: title + date, the two totals, the top-5 table, the per-rating table, then **all 60 books** (long on purpose).
The page-break trap is fixed with print CSS: `tr { break-inside: avoid; }` (no row cut in half) and a `<thead>` with `display: table-header-group` (the header row repeats on every page). Extras: a footer with page numbers on every page, and a dated download name.

Page 1 of a generated report:

![Page 1 of the books report](./docs/report-page1.png)

## Proof: POST → download

PROOF_HERE

## Stage 4 — when would I move this out of the request?

Generating one report takes about a second, which is fine for one person clicking one button. As soon as reports get bigger (thousands of rows, many pages), many users generate them at the same time, or the PDF has to be emailed too, I would move the work into a **background job** (A7 pattern: `POST` returns `202` + an id immediately, the job runs query → render → save, `GET /reports/<id>` says pending/done), because a request that works for several seconds is fragile and keeps the user waiting.

## Stage 5 — ask twice, get one

The check protects against **duplicate work from duplicate requests**: a double-click, a browser retry or an impatient user clicking "Generate" again gets the report that already exists for today instead of a second PDF (a lock makes "check, then generate" one step, so even two requests arriving at the same moment produce one file). In the real world a missing check like this costs money: a "send monthly invoice" button that runs twice **charges or emails the customer twice**, which means refunds, support tickets and lost trust.

DUP_PROOF_HERE
