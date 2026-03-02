from __future__ import annotations

from app.sources.news._rss_base import RssSource


class GoogleNewsEthiopiaSource(RssSource):
    name = "google_news_et"
    display_name = "Google News Ethiopia"
    country = "et"
    language = "en"
    category = "news"
    feeds = [
        ("https://news.google.com/rss?hl=en&gl=ET&ceid=ET:en", "headlines"),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx1YlY4U0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=ET&ceid=ET:en",
            "world",
        ),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx6TVdZU0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=ET&ceid=ET:en",
            "business",
        ),
    ]
