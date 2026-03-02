from __future__ import annotations

from app.sources.news._rss_base import RssSource


class GoogleNewsCambodiaSource(RssSource):
    name = "google_news_kh"
    display_name = "Google News Cambodia"
    country = "kh"
    language = "en"
    category = "news"
    feeds = [
        ("https://news.google.com/rss?hl=en&gl=KH&ceid=KH:en", "headlines"),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx1YlY4U0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=KH&ceid=KH:en",
            "world",
        ),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx6TVdZU0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=KH&ceid=KH:en",
            "business",
        ),
    ]
