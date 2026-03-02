from __future__ import annotations

from app.sources.news._rss_base import RssSource


class GoogleNewsPortugalSource(RssSource):
    name = "google_news_pt"
    display_name = "Google News Portugal"
    country = "pt"
    language = "en"
    category = "news"
    feeds = [
        ("https://news.google.com/rss?hl=en&gl=PT&ceid=PT:en", "headlines"),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx1YlY4U0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=PT&ceid=PT:en",
            "world",
        ),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx6TVdZU0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=PT&ceid=PT:en",
            "business",
        ),
    ]
