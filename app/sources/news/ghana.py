from __future__ import annotations

from app.sources.news._rss_base import RssSource


class GoogleNewsGhanaSource(RssSource):
    name = "google_news_gh"
    display_name = "Google News Ghana"
    country = "gh"
    language = "en"
    category = "news"
    feeds = [
        ("https://news.google.com/rss?hl=en&gl=GH&ceid=GH:en", "headlines"),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx1YlY4U0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=GH&ceid=GH:en",
            "world",
        ),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx6TVdZU0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=GH&ceid=GH:en",
            "business",
        ),
    ]
