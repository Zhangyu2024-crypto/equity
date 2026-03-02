from __future__ import annotations

from app.sources.news._rss_base import RssSource


class NHKWorldSource(RssSource):
    name = "nhk_world"
    display_name = "NHK World"
    country = "jp"
    language = "en"
    category = "news"
    feeds = [
        ("https://www3.nhk.or.jp/rss/news/cat0.xml", "world"),
    ]
