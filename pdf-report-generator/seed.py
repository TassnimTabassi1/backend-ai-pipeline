"""Seed report.db with the 60 books collected by the A9 scraper (Option B).
Safe to run twice: it deletes all rows first, so there is always exactly one clean copy."""
import json
from pathlib import Path

from db import HERE, connect

BOOKS_JSON = HERE.parent / "scraper" / "output" / "books.json"


def seed():
    books = json.loads(Path(BOOKS_JSON).read_text(encoding="utf-8"))
    with connect() as conn:
        conn.execute("DELETE FROM books")  # start clean -> running twice does not double the rows
        conn.executemany(
            "INSERT INTO books (title, price, rating, url) VALUES (?, ?, ?, ?)",
            [(b["title"], b["price_gbp"], b["rating"], b["product_url"]) for b in books],
        )
        count = conn.execute("SELECT COUNT(*) FROM books").fetchone()[0]
    print(f"Seeded {count} books into report.db")


if __name__ == "__main__":
    seed()
