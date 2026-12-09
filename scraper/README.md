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
| robots.txt | Requested `https://books.toscrape.com/robots.txt` once: **ROBOTS_RESULT** |
| Why appropriate? | The site exists for scraping practice, the data is public and fake, and the volume is tiny (63 pages, fetched once and then cached). |

I will not reuse this code on another site without checking its rules and terms first.
