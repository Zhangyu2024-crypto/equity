from __future__ import annotations

from app.sources.news._rss_base import RssSource


class GoogleNewsGermanySource(RssSource):
    name = "google_news_de"
    display_name = "Google News Germany"
    country = "de"
    language = "en"
    category = "news"
    feeds = [
        ("https://news.google.com/rss?hl=en&gl=DE&ceid=DE:en", "headlines"),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx1YlY4U0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=DE&ceid=DE:en",
            "world",
        ),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx6TVdZU0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=DE&ceid=DE:en",
            "business",
        ),
    ]
