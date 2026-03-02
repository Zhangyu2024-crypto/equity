from __future__ import annotations

from app.sources.news._rss_base import RssSource


class YonhapSource(RssSource):
    name = "yonhap"
    display_name = "Yonhap News"
    country = "kr"
    language = "en"
    category = "news"
    feeds = [
        ("https://en.yna.co.kr/RSS/news.xml", "world"),
    ]
