from __future__ import annotations

from app.sources.news._rss_base import RssSource


class GoogleNewsPeruSource(RssSource):
    name = "google_news_pe"
    display_name = "Google News Peru"
    country = "pe"
    language = "en"
    category = "news"
    feeds = [
        ("https://news.google.com/rss?hl=en&gl=PE&ceid=PE:en", "headlines"),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx1YlY4U0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=PE&ceid=PE:en",
            "world",
        ),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx6TVdZU0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=PE&ceid=PE:en",
            "business",
        ),
    ]
