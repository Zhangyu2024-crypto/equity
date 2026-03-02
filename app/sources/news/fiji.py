from __future__ import annotations

from app.sources.news._rss_base import RssSource


class GoogleNewsFijiSource(RssSource):
    name = "google_news_fj"
    display_name = "Google News Fiji"
    country = "fj"
    language = "en"
    category = "news"
    feeds = [
        ("https://news.google.com/rss?hl=en&gl=FJ&ceid=FJ:en", "headlines"),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx1YlY4U0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=FJ&ceid=FJ:en",
            "world",
        ),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx6TVdZU0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=FJ&ceid=FJ:en",
            "business",
        ),
    ]
