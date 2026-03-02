from __future__ import annotations

from app.sources.news._rss_base import RssSource


class GoogleNewsUzbekistanSource(RssSource):
    name = "google_news_uz"
    display_name = "Google News Uzbekistan"
    country = "uz"
    language = "en"
    category = "news"
    feeds = [
        ("https://news.google.com/rss?hl=en&gl=UZ&ceid=UZ:en", "headlines"),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx1YlY4U0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=UZ&ceid=UZ:en",
            "world",
        ),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx6TVdZU0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=UZ&ceid=UZ:en",
            "business",
        ),
    ]
