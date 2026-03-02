from __future__ import annotations

from app.sources.news._rss_base import RssSource


class AkipressSource(RssSource):
    name = "akipress"
    display_name = "AKIpress"
    country = "kg"
    language = "en"
    category = "news"
    feeds = [
        ("https://akipress.com/rss_en.xml", "world"),
    ]


class AstanaTimes(RssSource):
    name = "astana_times"
    display_name = "Astana Times"
    country = "kz"
    language = "en"
    category = "news"
    feeds = [
        ("https://astanatimes.com/feed/", "world"),
    ]
