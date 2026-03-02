from __future__ import annotations

from app.sources.news._rss_base import RssSource


class GoogleNewsGeorgiaSource(RssSource):
    name = "google_news_ge"
    display_name = "Google News Georgia"
    country = "ge"
    language = "en"
    category = "news"
    feeds = [
        ("https://news.google.com/rss?hl=en&gl=GE&ceid=GE:en", "headlines"),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx1YlY4U0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=GE&ceid=GE:en",
            "world",
        ),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx6TVdZU0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=GE&ceid=GE:en",
            "business",
        ),
    ]
