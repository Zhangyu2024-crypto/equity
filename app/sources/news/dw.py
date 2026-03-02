from __future__ import annotations

from app.sources.news._rss_base import RssSource


class DeutscheWelleSource(RssSource):
    name = "deutsche_welle"
    display_name = "Deutsche Welle"
    country = "eu"
    language = "en"
    category = "news"
    feeds = [
        ("https://rss.dw.com/rdf/rss-en-world", "world"),
        ("https://rss.dw.com/rdf/rss-en-bus", "business"),
        ("https://rss.dw.com/rdf/rss-en-sci", "technology"),
    ]
