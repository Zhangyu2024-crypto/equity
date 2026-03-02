from __future__ import annotations

from app.sources.news._rss_base import RssSource


class DawnSource(RssSource):
    name = "dawn"
    display_name = "Dawn"
    country = "pk"
    language = "en"
    category = "news"
    feeds = [
        ("https://www.dawn.com/feeds/home", "world"),
    ]
