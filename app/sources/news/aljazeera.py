from __future__ import annotations

from app.sources.news._rss_base import RssSource


class AlJazeeraSource(RssSource):
    name = "al_jazeera"
    display_name = "Al Jazeera"
    country = "intl"
    language = "en"
    category = "news"
    feeds = [
        ("https://www.aljazeera.com/xml/rss/all.xml", "world"),
    ]
