from __future__ import annotations

from app.sources.news._rss_base import RssSource


class CBCSource(RssSource):
    name = "cbc"
    display_name = "CBC News"
    country = "ca"
    language = "en"
    category = "news"
    feeds = [
        ("https://www.cbc.ca/webfeed/rss/rss-topstories", "world"),
        ("https://www.cbc.ca/webfeed/rss/rss-business", "business"),
        ("https://www.cbc.ca/webfeed/rss/rss-technology", "technology"),
    ]
