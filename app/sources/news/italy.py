from __future__ import annotations

from app.sources.news._rss_base import RssSource


class TheLocalITSource(RssSource):
    name = "the_local_it"
    display_name = "The Local IT"
    country = "it"
    language = "en"
    category = "news"
    feeds = [
        ("https://www.thelocal.it/feed/", "world"),
    ]
