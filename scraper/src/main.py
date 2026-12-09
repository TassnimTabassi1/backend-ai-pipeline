"""A9 - The polite scraper (Books to Scrape, first 3 catalogue pages)."""
import os
import time
from pathlib import Path

import requests

START_URL = os.environ.get("SCRAPER_START_URL", "https://books.toscrape.com/catalogue/page-1.html")
USER_AGENT = "FlyRankInternship-A9/1.0 (+https://github.com/TassnimTabassi1/todo-api)"
TIMEOUT = 10  # seconds: never wait forever
DELAY = 1.0  # seconds between two real requests to the site

ROOT = Path(__file__).resolve().parent.parent  # the scraper/ folder
CACHE_DIR = ROOT / "cache"

session = requests.Session()
session.headers["User-Agent"] = USER_AGENT
last_request = 0.0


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
    url = requests.compat.urljoin(START_URL, "/robots.txt")
    response = session.get(url, timeout=TIMEOUT)
    if response.status_code == 404:
        result = "no robots file found (HTTP 404)"
    else:
        result = f"HTTP {response.status_code}: {response.text[:200]!r}"
    CACHE_DIR.mkdir(exist_ok=True)
    path.write_text(result, encoding="utf-8")
    print(f"ROBOTS     {result}")


def main():
    check_robots()
    fetch(START_URL, "catalogue-page-1.html")


if __name__ == "__main__":
    main()
