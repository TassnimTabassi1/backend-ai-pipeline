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
python -m uvicorn main:app --port 8001              # API on http://localhost:8001 (docs: /docs)
~~~

Then:

~~~bash
time curl -i -X POST http://localhost:8001/reports           # 201 + {"id": 1, "file": "/reports/1/file"} after a short pause
curl -o my-report.pdf http://localhost:8001/reports/1/file   # download the PDF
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

Real run (GitHub Codespace, 11 Dec 2026). The report is generated in **1.35 s**, well under the 60 s limit:

```
$ time curl -i -X POST http://localhost:8001/reports
HTTP/1.1 201 Created
content-type: application/json

{"id":1,"created_at":"2026-12-11T13:14:36Z","day":"2026-12-11","file":"/reports/1/file"}
real    0m1.354s
```

Download through the link:

```
$ curl -sS -D - -o /tmp/report.pdf http://localhost:8001/reports/1/file
HTTP/1.1 200 OK
content-type: application/pdf
content-disposition: attachment; filename="books-report-2026-12-11-1.pdf"
content-length: 45325
```

Unknown id:

```
$ curl -i http://localhost:8001/reports/999
HTTP/1.1 404 Not Found

{"error":"Report 999 not found"}
```

## Stage 4 — when would I move this out of the request?

Generating one report takes about a second, which is fine for one person clicking one button. As soon as reports get bigger (thousands of rows, many pages), many users generate them at the same time, or the PDF has to be emailed too, I would move the work into a **background job** (A7 pattern: `POST` returns `202` + an id immediately, the job runs query → render → save, `GET /reports/<id>` says pending/done), because a request that works for several seconds is fragile and keeps the user waiting.

## Stage 5 — ask twice, get one

The check protects against **duplicate work from duplicate requests**: a double-click, a browser retry or an impatient user clicking "Generate" again gets the report that already exists for today instead of a second PDF (a lock makes "check, then generate" one step, so even two requests arriving at the same moment produce one file). In the real world a missing check like this costs money: a "send monthly invoice" button that runs twice **charges or emails the customer twice**, which means refunds, support tickets and lost trust.

Real run: two POSTs sent **at the same moment** both get report 1 back (200), no second file:

```
$ curl -s -w " -> %{http_code}\n" -X POST http://localhost:8001/reports & curl -s -w " -> %{http_code}\n" -X POST http://localhost:8001/reports & wait
{"id":1,"created_at":"2026-12-11T13:14:36Z","day":"2026-12-11","file":"/reports/1/file"} -> 200
{"id":1,"created_at":"2026-12-11T13:14:36Z","day":"2026-12-11","file":"/reports/1/file"} -> 200
```

With `{"force": true}` a new report is made on purpose (201). I sent it twice, so reports 2 and 3 exist:

```
$ curl -s -w " -> %{http_code}\n" -X POST http://localhost:8001/reports -H "Content-Type: application/json" -d '{"force": true}'
{"id":3,"created_at":"2026-12-11T13:27:46Z","day":"2026-12-11","file":"/reports/3/file"} -> 201

$ curl -s http://localhost:8001/reports
[{"id":3,...,"file":"/reports/3/file"},{"id":2,...,"file":"/reports/2/file"},{"id":1,...,"file":"/reports/1/file"}]
```