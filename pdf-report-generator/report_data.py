"""Stage 2: aggregation. 60 rows in, a few numbers out."""
import json

from db import connect

# The SQL that feeds the report (also pasted in the README).
SQL_TOTAL_BOOKS = "SELECT COUNT(*) AS total_books FROM books"
SQL_AVG_PRICE = "SELECT ROUND(AVG(price), 2) AS average_price FROM books"
SQL_TOP5 = "SELECT title, price, rating FROM books ORDER BY price DESC LIMIT 5"
SQL_PER_RATING = "SELECT rating, COUNT(*) AS books FROM books GROUP BY rating ORDER BY rating DESC"
SQL_ALL_BOOKS = "SELECT title, price, rating FROM books ORDER BY title"


def get_report_data():
    with connect() as conn:
        return {
            "total_books": conn.execute(SQL_TOTAL_BOOKS).fetchone()["total_books"],
            "average_price": conn.execute(SQL_AVG_PRICE).fetchone()["average_price"],
            "top5_most_expensive": [dict(r) for r in conn.execute(SQL_TOP5)],
            "books_per_rating": [dict(r) for r in conn.execute(SQL_PER_RATING)],
            "all_books": [dict(r) for r in conn.execute(SQL_ALL_BOOKS)],  # for the long table in the PDF
        }


if __name__ == "__main__":
    data = get_report_data()
    data.pop("all_books")  # the 4 report sections only; the long list is just for the PDF table
    print(json.dumps(data, indent=2, ensure_ascii=False))
