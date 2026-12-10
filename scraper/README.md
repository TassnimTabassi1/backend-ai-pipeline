# A9 — The polite scraper

A small, polite scraper that collects the 60 books listed on the first 3 catalogue pages of
[Books to Scrape](https://books.toscrape.com) and turns the HTML into clean, validated JSON.

## Target classification

| Question | Answer |
|---|---|
| Which site? | `https://books.toscrape.com` |
| Why this site? | [toscrape.com](https://toscrape.com) says it is a **sandbox built for people to practise web scraping**. That is my permission. |
| How much? | Only the **first 3 catalogue pages** (60 books) and their 60 detail pages. Nothing else. |
| What data? | Public book info only: title, price, availability, star rating, description, page URL. No personal data. |
| robots.txt | Requested `https://books.toscrape.com/robots.txt` once: **no robots file found (HTTP 404)** |
| Why appropriate? | The site exists for scraping practice, the data is public and fake, and the volume is tiny (63 pages, fetched once and then cached). |

I will not reuse this code on another site without checking its rules and terms first.

## How to run (Python lane)

Requirements: Python 3.10+. From the repo root:

~~~bash
cd scraper
pip install -r requirements.txt
python src/main.py
~~~

Output (in `scraper/output/`):
- `books.json`: the 60 validated books
- `errors.json`: records that failed the schema, with the reason (empty on a clean run)
- `run-report.json`: what happened during the run

To prove that one broken page can't kill the run: `python src/main.py --test-failure`
(adds one made-up book URL → it is logged as failed, the 60 good records survive).

Tools: **Requests** (HTTP), **Beautiful Soup** (HTML parsing), **Pydantic** (schema validation), built-in `json`.

## Pipeline

`fetch → extract → normalize → validate → store → report`, all in `src/main.py`:

1. **Fetch**: download a page once, save it in `cache/`, and read the cache on every later run.
2. **Discover**: on catalogue page 1, collect the 20 book links, follow the site's own **next** link to pages 2 and 3, then stop. Relative links become absolute with `urljoin`, and duplicates are removed.
3. **Extract**: on each book page, read only the product area (`div.product_main`) and keep the 8 raw fields.
4. **Normalize**: `"£51.77"` → `51.77`, `"Three"` → `3`. The raw text is kept next to the clean value.
5. **Validate**: every record is checked against the Pydantic schema before it is stored. Failures go to `errors.json`.
6. **Store**: `books.json`, keyed by `product_url`, so a rerun gives the same 60 records (idempotent), not 120.
7. **Report**: `run-report.json`.

## Record schema

| Field | Type | Notes |
|---|---|---|
| `title` | string | required, not empty |
| `product_url` | string | absolute URL, the record's **identity** (canonical URL) |
| `price_text` | string | raw, e.g. `"£51.77"` |
| `price_gbp` | number ≥ 0 | clean, e.g. `51.77` |
| `availability_text` | string | raw, e.g. `"In stock (22 available)"` |
| `rating_text` | string | raw, e.g. `"Three"` |
| `rating` | integer 1–5 | clean, e.g. `3` |
| `description` | string or `null` | `null` when the page has no description (never invented) |
| `source_page` | string | provenance: the catalogue page where the book was found |
| `fetched_at` | string (UTC) | provenance: when the page was downloaded |

## Politeness rules

- **Honest user-agent:** `FlyRankInternship-A9/1.0 (+https://github.com/TassnimTabassi1/todo-api)`
- **Timeout:** 10 seconds per request, never wait forever.
- **Delay:** at least **1 second** between two real requests (the assignment asks for ≥ 0.5 s).
- **Status check:** only `200` is parsed. Anything else is a failed page.
- **Retry:** once, only for timeouts/network errors and `5xx`. Never for `404` or `403`.
- **Cache:** every page is downloaded **once**. Reruns read `cache/` (git-ignored) and send no request.

## Proof: a real run

~~~json
{
  "started_at": "2026-12-10T20:36:30Z",
  "duration_seconds": 62.62,
  "pages_fetched": 63,
  "cache_hits": 0,
  "valid_records": 60,
  "invalid_records": 0,
  "failed_pages": 0,
  "failures": []
}
~~~

## Why no browser?

The book data is already in the HTML the server sends, so a plain HTTP request is enough. A browser (Playwright) would only add time, memory and cost.

## One honest limitation

The cache never expires: if a price changes on the site, my scraper keeps the old cached page until `cache/` is deleted. It also only handles the exact HTML structure of Books to Scrape. If the site changed its layout, the selectors would need updating.

## Ethics note

Use an official API when one exists instead of scraping. Never bypass a login, a paywall or a block. If a site says no (robots.txt, terms, `403`), respect it. Collect only the data you actually need, slowly, and say who you are.
