from __future__ import annotations

from app.sources.news._rss_base import RssSource


class GoogleNewsSriLankaSource(RssSource):
    name = "google_news_lk"
    display_name = "Google News Sri Lanka"
    country = "lk"
    language = "en"
    category = "news"
    feeds = [
        ("https://news.google.com/rss?hl=en&gl=LK&ceid=LK:en", "headlines"),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx1YlY4U0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=LK&ceid=LK:en",
            "world",
        ),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx6TVdZU0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=LK&ceid=LK:en",
            "business",
        ),
    ]
