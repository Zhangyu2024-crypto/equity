from __future__ import annotations

from app.sources.news._rss_base import RssSource


class VnExpressSource(RssSource):
    name = "vnexpress"
    display_name = "VnExpress"
    country = "vn"
    language = "en"
    category = "news"
    feeds = [
        ("https://e.vnexpress.net/rss/news.rss", "world"),
        ("https://e.vnexpress.net/rss/business.rss", "business"),
    ]
