from __future__ import annotations

from app.sources.news._rss_base import RssSource


class NPRSource(RssSource):
    name = "npr"
    display_name = "NPR"
    country = "us"
    language = "en"
    category = "news"
    feeds = [
        ("https://feeds.npr.org/1004/rss.xml", "world"),
        ("https://feeds.npr.org/1006/rss.xml", "business"),
        ("https://feeds.npr.org/1014/rss.xml", "politics"),
    ]
