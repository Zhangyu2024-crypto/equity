from __future__ import annotations

from app.sources.news._rss_base import RssSource


class GoogleNewsChileSource(RssSource):
    name = "google_news_cl"
    display_name = "Google News Chile"
    country = "cl"
    language = "en"
    category = "news"
    feeds = [
        ("https://news.google.com/rss?hl=en&gl=CL&ceid=CL:en", "headlines"),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx1YlY4U0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=CL&ceid=CL:en",
            "world",
        ),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx6TVdZU0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=CL&ceid=CL:en",
            "business",
        ),
    ]
