from __future__ import annotations

from app.sources.news._rss_base import RssSource


class CNASource(RssSource):
    name = "cna_singapore"
    display_name = "Channel NewsAsia"
    country = "sg"
    language = "en"
    category = "news"
    feeds = [
        ("https://www.channelnewsasia.com/api/v1/rss-outbound-feed?_format=xml", "world"),
    ]
