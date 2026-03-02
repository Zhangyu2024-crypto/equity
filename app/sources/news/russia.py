from __future__ import annotations

from app.sources.news._rss_base import RssSource


class TASSSource(RssSource):
    name = "tass"
    display_name = "TASS"
    country = "ru"
    language = "en"
    category = "news"
    feeds = [
        ("https://tass.com/rss/v2.xml", "world"),
    ]
