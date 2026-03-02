from __future__ import annotations

from app.sources.news._rss_base import RssSource


class GoogleNewsNepalSource(RssSource):
    name = "google_news_np"
    display_name = "Google News Nepal"
    country = "np"
    language = "en"
    category = "news"
    feeds = [
        ("https://news.google.com/rss?hl=en&gl=NP&ceid=NP:en", "headlines"),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx1YlY4U0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=NP&ceid=NP:en",
            "world",
        ),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx6TVdZU0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=NP&ceid=NP:en",
            "business",
        ),
    ]
