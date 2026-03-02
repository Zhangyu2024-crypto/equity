from __future__ import annotations

from app.sources.news._rss_base import RssSource


class GoogleNewsDominicanRepublicSource(RssSource):
    name = "google_news_do"
    display_name = "Google News Dominican Republic"
    country = "do"
    language = "en"
    category = "news"
    feeds = [
        ("https://news.google.com/rss?hl=en&gl=DO&ceid=DO:en", "headlines"),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx1YlY4U0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=DO&ceid=DO:en",
            "world",
        ),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx6TVdZU0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=DO&ceid=DO:en",
            "business",
        ),
    ]
