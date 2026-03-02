from __future__ import annotations

from app.sources.news._rss_base import RssSource


class GoogleNewsZimbabweSource(RssSource):
    name = "google_news_zw"
    display_name = "Google News Zimbabwe"
    country = "zw"
    language = "en"
    category = "news"
    feeds = [
        ("https://news.google.com/rss?hl=en&gl=ZW&ceid=ZW:en", "headlines"),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx1YlY4U0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=ZW&ceid=ZW:en",
            "world",
        ),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx6TVdZU0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=ZW&ceid=ZW:en",
            "business",
        ),
    ]
