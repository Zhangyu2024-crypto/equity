from __future__ import annotations

from app.sources.news._rss_base import RssSource


class EconomistSource(RssSource):
    name = "economist"
    display_name = "The Economist"
    country = "uk"
    language = "en"
    category = "news"
    feeds = [
        ("https://www.economist.com/international/rss.xml", "world"),
    ]
