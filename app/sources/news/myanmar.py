from __future__ import annotations

from app.sources.news._rss_base import RssSource


class GoogleNewsMyanmarSource(RssSource):
    name = "google_news_mm"
    display_name = "Google News Myanmar"
    country = "mm"
    language = "en"
    category = "news"
    feeds = [
        ("https://news.google.com/rss?hl=en&gl=MM&ceid=MM:en", "headlines"),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx1YlY4U0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=MM&ceid=MM:en",
            "world",
        ),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx6TVdZU0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=MM&ceid=MM:en",
            "business",
        ),
    ]
