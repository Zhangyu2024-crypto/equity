from __future__ import annotations

from app.sources.news._rss_base import RssSource


class TehranTimesSource(RssSource):
    name = "tehran_times"
    display_name = "Tehran Times"
    country = "ir"
    language = "en"
    category = "news"
    feeds = [
        ("https://www.tehrantimes.com/rss", "world"),
    ]
