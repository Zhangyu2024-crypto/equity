from __future__ import annotations

from app.sources.news._rss_base import RssSource


class GoogleNewsQatarSource(RssSource):
    name = "google_news_qa"
    display_name = "Google News Qatar"
    country = "qa"
    language = "en"
    category = "news"
    feeds = [
        ("https://news.google.com/rss?hl=en&gl=QA&ceid=QA:en", "headlines"),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx1YlY4U0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=QA&ceid=QA:en",
            "world",
        ),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx6TVdZU0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=QA&ceid=QA:en",
            "business",
        ),
    ]
