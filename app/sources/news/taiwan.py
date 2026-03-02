from __future__ import annotations

from app.sources.news._rss_base import RssSource


class GoogleNewsTaiwanSource(RssSource):
    name = "google_news_tw"
    display_name = "Google News Taiwan"
    country = "tw"
    language = "en"
    category = "news"
    feeds = [
        ("https://news.google.com/rss?hl=en&gl=TW&ceid=TW:en", "headlines"),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx1YlY4U0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=TW&ceid=TW:en",
            "world",
        ),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx6TVdZU0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=TW&ceid=TW:en",
            "business",
        ),
    ]
