from __future__ import annotations

from app.sources.news._rss_base import RssSource


class PhilippineStarSource(RssSource):
    name = "philippine_star"
    display_name = "Philippine Star"
    country = "ph"
    language = "en"
    category = "news"
    feeds = [
        ("https://www.philstar.com/rss/headlines", "world"),
        ("https://www.philstar.com/rss/business", "business"),
    ]
