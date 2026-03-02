from __future__ import annotations

from app.sources.news._rss_base import RssSource


class GuardianSource(RssSource):
    name = "guardian"
    display_name = "The Guardian"
    country = "uk"
    language = "en"
    category = "news"
    feeds = [
        ("https://www.theguardian.com/world/rss", "world"),
        ("https://www.theguardian.com/business/rss", "business"),
        ("https://www.theguardian.com/technology/rss", "technology"),
        ("https://www.theguardian.com/politics/rss", "politics"),
    ]
