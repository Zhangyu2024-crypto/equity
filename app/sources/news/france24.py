from __future__ import annotations

from app.sources.news._rss_base import RssSource


class France24Source(RssSource):
    name = "france24"
    display_name = "France 24"
    country = "eu"
    language = "en"
    category = "news"
    feeds = [
        ("https://www.france24.com/en/rss", "world"),
        ("https://www.france24.com/en/europe/rss", "world"),
        ("https://www.france24.com/en/americas/rss", "world"),
    ]
