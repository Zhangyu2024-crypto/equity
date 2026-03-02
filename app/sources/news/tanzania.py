from __future__ import annotations

from app.sources.news._rss_base import RssSource


class GoogleNewsTanzaniaSource(RssSource):
    name = "google_news_tz"
    display_name = "Google News Tanzania"
    country = "tz"
    language = "en"
    category = "news"
    feeds = [
        ("https://news.google.com/rss?hl=en&gl=TZ&ceid=TZ:en", "headlines"),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx1YlY4U0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=TZ&ceid=TZ:en",
            "world",
        ),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx6TVdZU0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=TZ&ceid=TZ:en",
            "business",
        ),
    ]
