"""A9 - The polite scraper (Books to Scrape, first 3 catalogue pages)."""
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin

START_URL = os.environ.get("SCRAPER_START_URL", "https://books.toscrape.com/catalogue/page-1.html")
USER_AGENT = "FlyRankInternship-A9/1.0 (+https://github.com/TassnimTabassi1/todo-api)"
TIMEOUT = 10  # seconds: never wait forever
DELAY = 1.0  # seconds between two real requests to the site
MAX_PAGES = 3  # scope: only the first 3 catalogue pages

ROOT = Path(__file__).resolve().parent.parent  # the scraper/ folder
CACHE_DIR = ROOT / "cache"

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
        print(f"CACHE HIT  {cache_name} ({len(html)} chars)")
        return html

    wait = DELAY - (time.time() - last_request)  # be polite: at most 1 request per second
    if wait > 0:
        time.sleep(wait)
    last_request = time.time()

    response = session.get(url, timeout=TIMEOUT)
    if response.status_code != 200:  # only 200 means "here is your page"
        raise RuntimeError(f"HTTP {response.status_code} for {url}")

    html = response.content.decode("utf-8")  # the site is UTF-8 ("£" stays "£")
    CACHE_DIR.mkdir(exist_ok=True)
    path.write_text(html, encoding="utf-8")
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


def main():
    check_robots()
    raw_records = [extract_book(url, source) for url, source in discover_books()]
    print(json.dumps(raw_records[0], indent=2, ensure_ascii=False))
    print(f"detail_pages={len(raw_records)}")


if __name__ == "__main__":
    main()
