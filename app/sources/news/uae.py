from __future__ import annotations

from app.sources.news._rss_base import RssSource


class GoogleNewsUAESource(RssSource):
    name = "google_news_ae"
    display_name = "Google News UAE"
    country = "ae"
    language = "en"
    category = "news"
    feeds = [
        ("https://news.google.com/rss?hl=en&gl=AE&ceid=AE:en", "headlines"),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx1YlY4U0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=AE&ceid=AE:en",
            "world",
        ),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx6TVdZU0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=AE&ceid=AE:en",
            "business",
        ),
    ]
