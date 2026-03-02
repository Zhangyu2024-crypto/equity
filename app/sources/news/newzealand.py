from __future__ import annotations

from app.sources.news._rss_base import RssSource


class RNZSource(RssSource):
    name = "rnz"
    display_name = "RNZ"
    country = "nz"
    language = "en"
    category = "news"
    feeds = [
        ("https://www.rnz.co.nz/rss/national.xml", "world"),
        ("https://www.rnz.co.nz/rss/world.xml", "world"),
    ]
