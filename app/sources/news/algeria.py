from __future__ import annotations

from app.sources.news._rss_base import RssSource


class GoogleNewsAlgeriaSource(RssSource):
    name = "google_news_dz"
    display_name = "Google News Algeria"
    country = "dz"
    language = "en"
    category = "news"
    feeds = [
        ("https://news.google.com/rss?hl=en&gl=DZ&ceid=DZ:en", "headlines"),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx1YlY4U0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=DZ&ceid=DZ:en",
            "world",
        ),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx6TVdZU0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=DZ&ceid=DZ:en",
            "business",
        ),
    ]
