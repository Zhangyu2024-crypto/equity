from __future__ import annotations

from app.sources.news._rss_base import RssSource


class GoogleNewsMoroccoSource(RssSource):
    name = "google_news_ma"
    display_name = "Google News Morocco"
    country = "ma"
    language = "en"
    category = "news"
    feeds = [
        ("https://news.google.com/rss?hl=en&gl=MA&ceid=MA:en", "headlines"),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx1YlY4U0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=MA&ceid=MA:en",
            "world",
        ),
        (
            "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx6TVdZU0FtVnVHZ0pWVXlnQVAB"
            "?hl=en&gl=MA&ceid=MA:en",
            "business",
        ),
    ]
