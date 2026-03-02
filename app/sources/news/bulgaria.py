from __future__ import annotations

from app.sources.news._rss_base import RssSource


class GoogleNewsBulgariaSource(RssSource):
    name = "google_news_bg"
    display_name = "Google News Bulgaria"
    country = "bg"
    language = "en"
    category = "news"
    feeds = [
        ("https://news.google.com/rss?hl=en&gl=BG&ceid=BG:en", "headlines"),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx1YlY4U0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=BG&ceid=BG:en",
            "world",
        ),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx6TVdZU0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=BG&ceid=BG:en",
            "business",
        ),
    ]
