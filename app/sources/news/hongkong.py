from __future__ import annotations

from app.sources.news._rss_base import RssSource


class GoogleNewsHongKongSource(RssSource):
    name = "google_news_hk"
    display_name = "Google News Hong Kong"
    country = "hk"
    language = "en"
    category = "news"
    feeds = [
        ("https://news.google.com/rss?hl=en&gl=HK&ceid=HK:en", "headlines"),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx1YlY4U0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=HK&ceid=HK:en",
            "world",
        ),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx6TVdZU0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=HK&ceid=HK:en",
            "business",
        ),
    ]
