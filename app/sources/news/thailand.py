from __future__ import annotations

from app.sources.news._rss_base import RssSource


class BangkokPostSource(RssSource):
    name = "bangkok_post"
    display_name = "Bangkok Post"
    country = "th"
    language = "en"
    category = "news"
    feeds = [
        ("https://www.bangkokpost.com/rss/data/topstories.xml", "world"),
    ]
