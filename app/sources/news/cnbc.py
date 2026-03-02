from __future__ import annotations

from app.sources.news._rss_base import RssSource


class CNBCSource(RssSource):
    name = "cnbc"
    display_name = "CNBC"
    country = "us"
    language = "en"
    category = "news"
    feeds = [
        ("https://www.cnbc.com/id/100727362/device/rss/rss.html", "world"),
        ("https://www.cnbc.com/id/10001147/device/rss/rss.html", "business"),
        ("https://www.cnbc.com/id/19854910/device/rss/rss.html", "technology"),
    ]
