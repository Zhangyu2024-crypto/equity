from __future__ import annotations

from app.sources.news._rss_base import RssSource


class GoogleNewsGreeceSource(RssSource):
    name = "google_news_gr"
    display_name = "Google News Greece"
    country = "gr"
    language = "en"
    category = "news"
    feeds = [
        ("https://news.google.com/rss?hl=en&gl=GR&ceid=GR:en", "headlines"),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx1YlY4U0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=GR&ceid=GR:en",
            "world",
        ),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx6TVdZU0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=GR&ceid=GR:en",
            "business",
        ),
    ]
