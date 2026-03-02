from __future__ import annotations

from app.sources.news._rss_base import RssSource


class BBCNewsSource(RssSource):
    name = "bbc_news"
    display_name = "BBC News"
    country = "uk"
    language = "en"
    category = "news"
    feeds = [
        ("https://feeds.bbci.co.uk/news/world/rss.xml", "world"),
        ("https://feeds.bbci.co.uk/news/business/rss.xml", "business"),
        ("https://feeds.bbci.co.uk/news/technology/rss.xml", "technology"),
        ("https://feeds.bbci.co.uk/news/politics/rss.xml", "politics"),
    ]
