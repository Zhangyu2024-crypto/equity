from __future__ import annotations

from app.sources.news._rss_base import RssSource


class GoogleNewsPapuaNewGuineaSource(RssSource):
    name = "google_news_pg"
    display_name = "Google News Papua New Guinea"
    country = "pg"
    language = "en"
    category = "news"
    feeds = [
        ("https://news.google.com/rss?hl=en&gl=PG&ceid=PG:en", "headlines"),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx1YlY4U0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=PG&ceid=PG:en",
            "world",
        ),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx6TVdZU0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=PG&ceid=PG:en",
            "business",
        ),
    ]
