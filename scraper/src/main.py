"""A9 - The polite scraper (Books to Scrape, first 3 catalogue pages)."""
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
from pydantic import BaseModel, Field, ValidationError
from bs4 import BeautifulSoup
from urllib.parse import urljoin

START_URL = os.environ.get("SCRAPER_START_URL", "https://books.toscrape.com/catalogue/page-1.html")
USER_AGENT = "FlyRankInternship-A9/1.0 (+https://github.com/TassnimTabassi1/todo-api)"
TIMEOUT = 10  # seconds: never wait forever
DELAY = 1.0  # seconds between two real requests to the site
MAX_PAGES = 3  # scope: only the first 3 catalogue pages

ROOT = Path(__file__).resolve().parent.parent  # the scraper/ folder
CACHE_DIR = ROOT / "cache"
OUTPUT_DIR = ROOT / "output"

# A made-up book URL, added only with --test-failure, to prove one bad page can't kill the run.
FAKE_URL = urljoin(START_URL, "this-book-does-not-exist_0/index.html")

stats = {"pages_fetched": 0, "cache_hits": 0}

session = requests.Session()
session.headers["User-Agent"] = USER_AGENT
last_request = 0.0


def fetched_at(cache_name):
    """Provenance: when the page was downloaded (= when its cache file was written), in UTC."""
    mtime = (CACHE_DIR / cache_name).stat().st_mtime
    return datetime.fromtimestamp(mtime, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def cache_name_for(url):
    """books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html -> book-a-light-in-the-attic_1000.html"""
    return "book-" + url.rstrip("/").split("/")[-2] + ".html"


def fetch(url, cache_name):
    """Returns the HTML of url. Reads the cache if we already have it, otherwise asks the site once."""
    global last_request
    path = CACHE_DIR / cache_name
    if path.exists():
        html = path.read_text(encoding="utf-8")
        stats["cache_hits"] += 1
        print(f"CACHE HIT  {cache_name} ({len(html)} chars)")
        return html

    for attempt in (1, 2):  # one retry, only for timeouts / network errors / 5xx
        wait = DELAY - (time.time() - last_request)  # be polite: at most 1 request per second
        if wait > 0:
            time.sleep(wait)
        last_request = time.time()
        try:
            response = session.get(url, timeout=TIMEOUT)
        except requests.RequestException as e:
            if attempt == 1:
                print(f"RETRY      {url} ({type(e).__name__})")
                time.sleep(2)
                continue
            raise RuntimeError(f"{type(e).__name__} for {url}")
        if response.status_code >= 500 and attempt == 1:
            print(f"RETRY      {url} (HTTP {response.status_code})")
            time.sleep(2)
            continue
        break  # 200, 404, 403... -> no retry (asking again won't change a 404 or 403)

    if response.status_code != 200:  # only 200 means "here is your page"
        raise RuntimeError(f"HTTP {response.status_code} for {url}")

    html = response.content.decode("utf-8")  # the site is UTF-8 ("£" stays "£")
    CACHE_DIR.mkdir(exist_ok=True)
    path.write_text(html, encoding="utf-8")
    stats["pages_fetched"] += 1
    print(f"FETCH      {cache_name} ({len(html)} chars)")
    return html


def check_robots():
    """Stage 0: request robots.txt once and print what happened (result goes in the README)."""
    path = CACHE_DIR / "robots-result.txt"
    if path.exists():
        print(f"ROBOTS     (cached) {path.read_text(encoding='utf-8')}")
        return
    url = urljoin(START_URL, "/robots.txt")
    response = session.get(url, timeout=TIMEOUT)
    if response.status_code == 404:
        result = "no robots file found (HTTP 404)"
    else:
        result = f"HTTP {response.status_code}: {response.text[:200]!r}"
    CACHE_DIR.mkdir(exist_ok=True)
    path.write_text(result, encoding="utf-8")
    print(f"ROBOTS     {result}")


def discover_books():
    """Follows the site's own "next" link for 3 pages and returns (book_url, source_page) pairs."""
    books = []
    page_url = START_URL
    pages = 0
    while page_url and pages < MAX_PAGES:
        pages += 1
        soup = BeautifulSoup(fetch(page_url, f"catalogue-page-{pages}.html"), "html.parser")
        for link in soup.select("article.product_pod h3 a"):
            books.append((urljoin(page_url, link["href"]), page_url))  # relative -> absolute
        next_link = soup.select_one("li.next a")
        page_url = urljoin(page_url, next_link["href"]) if next_link else None

    unique = {}
    for url, source in books:  # remove duplicates, keep the first source page
        unique.setdefault(url, source)
    print(f"catalogue_pages={pages} discovered={len(books)} unique_urls={len(unique)}")
    return list(unique.items())


def text_or_none(element):
    return element.get_text(strip=True) if element else None


def extract_book(url, source_page):
    """Reads one book page and returns the raw record (8 keys, strings as they appear on the page)."""
    name = cache_name_for(url)
    soup = BeautifulSoup(fetch(url, name), "html.parser")
    main_box = soup.select_one("div.product_main")  # aim at the product area, not the whole page
    rating = main_box.select_one("p.star-rating") if main_box else None
    rating_text = next((c for c in rating["class"] if c != "star-rating"), None) if rating else None
    description = soup.select_one("#product_description ~ p")  # the <p> right after the heading
    return {
        "title": text_or_none(main_box.select_one("h1")) if main_box else None,
        "product_url": url,
        "price_text": text_or_none(main_box.select_one("p.price_color")) if main_box else None,
        "availability_text": " ".join(main_box.select_one("p.availability").get_text().split())
        if main_box and main_box.select_one("p.availability") else None,
        "rating_text": rating_text,
        "description": text_or_none(description),  # None when the book has no description
        "source_page": source_page,
        "fetched_at": fetched_at(name),
    }


RATINGS = {"One": 1, "Two": 2, "Three": 3, "Four": 4, "Five": 5}


class Book(BaseModel):
    """The schema: the shape every finished record must have before it is stored."""
    title: str = Field(min_length=1)
    product_url: str = Field(pattern=r"^https?://")  # canonical URL = the record's identity
    price_text: str
    price_gbp: float = Field(ge=0)
    availability_text: str
    rating_text: str
    rating: int = Field(ge=1, le=5)
    description: str | None = None  # optional: some books have none
    source_page: str = Field(pattern=r"^https?://")
    fetched_at: str


def normalize(raw):
    """Adds clean values next to the raw text: "£51.77" -> 51.77, "Three" -> 3."""
    record = dict(raw)
    price = (raw["price_text"] or "").replace("£", "").replace(",", "").strip()
    try:
        record["price_gbp"] = float(price)
    except ValueError:
        record["price_gbp"] = None  # not a number -> the schema will reject this record
    record["rating"] = RATINGS.get(raw["rating_text"])
    return record


def save_json(name, data):
    OUTPUT_DIR.mkdir(exist_ok=True)
    (OUTPUT_DIR / name).write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def main():
    started = datetime.now(timezone.utc)
    t0 = time.time()
    check_robots()
    books, errors, failed = {}, [], []

    targets = discover_books()
    if "--test-failure" in sys.argv:
        targets.append((FAKE_URL, START_URL))

    for url, source in targets:  # each page on its own: one bad page is logged and skipped
        try:
            record = normalize(extract_book(url, source))
        except Exception as e:
            print(f"FAILED     {url} ({e})")
            failed.append({"url": url, "reason": str(e)})
            continue
        try:
            book = Book(**record)  # validate BEFORE storing
            books[book.product_url] = book.model_dump()  # keyed by URL -> no duplicates
        except ValidationError as e:
            errors.append({"product_url": url, "reason": str(e)})

    save_json("books.json", sorted(books.values(), key=lambda b: b["product_url"]))
    save_json("errors.json", errors)
    report = {
        "started_at": started.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "duration_seconds": round(time.time() - t0, 2),
        "pages_fetched": stats["pages_fetched"],
        "cache_hits": stats["cache_hits"],
        "valid_records": len(books),
        "invalid_records": len(errors),
        "failed_pages": len(failed),
        "failures": failed,
    }
    save_json("run-report.json", report)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
