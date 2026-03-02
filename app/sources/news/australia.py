from __future__ import annotations

from app.sources.news._rss_base import RssSource


class ABCNewsAUSource(RssSource):
    name = "abc_australia"
    display_name = "ABC News AU"
    country = "au"
    language = "en"
    category = "news"
    feeds = [
        ("https://www.abc.net.au/news/feed/51120/rss.xml", "world"),
    ]
