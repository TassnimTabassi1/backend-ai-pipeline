"""Stage 3: numbers -> HTML page -> PDF file (printed by headless Chromium)."""
from datetime import datetime, timezone
from html import escape
from pathlib import Path

from playwright.sync_api import sync_playwright

STARS = {1: "★☆☆☆☆", 2: "★★☆☆☆", 3: "★★★☆☆", 4: "★★★★☆", 5: "★★★★★"}

CSS = """
  body { font-family: Arial, Helvetica, sans-serif; color: #1f2937; margin: 0; font-size: 12px; }
  h1 { font-size: 22px; margin: 0 0 4px; color: #111827; }
  h2 { font-size: 15px; margin: 22px 0 8px; color: #1e3a8a; border-bottom: 2px solid #1e3a8a; padding-bottom: 3px; }
  .muted { color: #6b7280; }
  .totals { display: flex; gap: 12px; margin-top: 14px; }
  .card { flex: 1; border: 1px solid #d1d5db; border-radius: 8px; padding: 10px 14px; background: #f9fafb; }
  .card .value { font-size: 24px; font-weight: bold; color: #1e3a8a; }
  table { width: 100%; border-collapse: collapse; }
  th, td { text-align: left; padding: 5px 8px; border-bottom: 1px solid #e5e7eb; vertical-align: top; }
  th { background: #1e3a8a; color: white; }
  td.num, th.num { text-align: right; white-space: nowrap; }
  tbody tr:nth-child(even) { background: #f3f4f6; }
  /* The page-break fix: never cut a row in half, and repeat the header row on every page. */
  tr { break-inside: avoid; }
  thead { display: table-header-group; }
"""


def _table(headers, rows):
    head = "".join(f'<th class="{c}">{escape(h)}</th>' for h, c in headers)
    body = "".join("<tr>" + "".join(f'<td class="{c}">{v}</td>' for v, c in row) + "</tr>" for row in rows)
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def build_html(data, generated_at=None):
    generated_at = generated_at or datetime.now(timezone.utc)
    top5 = _table(
        [("#", "num"), ("Title", ""), ("Price", "num"), ("Rating", "")],
        [((i, "num"), (escape(b["title"]), ""), (f"£{b['price']:.2f}", "num"), (STARS[b["rating"]], ""))
         for i, b in enumerate(data["top5_most_expensive"], 1)],
    )
    per_rating = _table(
        [("Rating", ""), ("Books", "num")],
        [((f"{STARS[r['rating']]} ({r['rating']})", ""), (r["books"], "num")) for r in data["books_per_rating"]],
    )
    all_books = _table(
        [("#", "num"), ("Title", ""), ("Price", "num"), ("Rating", "")],
        [((i, "num"), (escape(b["title"]), ""), (f"£{b['price']:.2f}", "num"), (STARS[b["rating"]], ""))
         for i, b in enumerate(data["all_books"], 1)],
    )
    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><style>{CSS}</style></head><body>
  <h1>Books report</h1>
  <div class="muted">Data: books.toscrape.com (collected by my A9 scraper) · generated {generated_at:%d %B %Y, %H:%M} UTC</div>
  <div class="totals">
    <div class="card"><div class="muted">Total books</div><div class="value">{data['total_books']}</div></div>
    <div class="card"><div class="muted">Average price</div><div class="value">£{data['average_price']:.2f}</div></div>
  </div>
  <h2>Top 5 most expensive books</h2>{top5}
  <h2>Books per star rating</h2>{per_rating}
  <h2>All books ({data['total_books']})</h2>{all_books}
</body></html>"""


def render_pdf(html, path):
    """Load the HTML in headless Chromium and 'print' it to an A4 PDF."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.set_content(html)
        page.pdf(
            path=str(path), format="A4", print_background=True,
            margin={"top": "15mm", "bottom": "18mm", "left": "12mm", "right": "12mm"},
            # repeating footer with page numbers on every page
            display_header_footer=True,
            header_template="<span></span>",
            footer_template='<div style="font-size:8px;color:#6b7280;width:100%;text-align:center;">'
                            'Books report · page <span class="pageNumber"></span> / <span class="totalPages"></span></div>',
        )
        browser.close()
    return path


if __name__ == "__main__":
    from db import HERE
    from report_data import get_report_data

    out = render_pdf(build_html(get_report_data()), HERE / "reports" / "test.pdf")
    print(f"Wrote {out}")
