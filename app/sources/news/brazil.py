from __future__ import annotations

from app.sources.news._rss_base import RssSource


class BrazilSource(RssSource):
    name = "brazil_report"
    display_name = "The Brazilian Report"
    country = "br"
    language = "en"
    category = "news"
    feeds = [
        ("https://brazilian.report/feed/", "world"),
    ]
