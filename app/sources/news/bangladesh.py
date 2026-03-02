from __future__ import annotations

from app.sources.news._rss_base import RssSource


class DhakaTribuneSource(RssSource):
    name = "dhaka_tribune"
    display_name = "Dhaka Tribune"
    country = "bd"
    language = "en"
    category = "news"
    feeds = [
        ("https://www.dhakatribune.com/rss.xml", "world"),
    ]
