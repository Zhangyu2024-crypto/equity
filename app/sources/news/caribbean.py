from __future__ import annotations

from app.sources.news._rss_base import RssSource


class JamaicaGleanerSource(RssSource):
    name = "jamaica_gleaner"
    display_name = "Jamaica Gleaner"
    country = "jm"
    language = "en"
    category = "news"
    feeds = [
        ("https://jamaica-gleaner.com/feed/rss.xml", "world"),
    ]


class LoopNewsSource(RssSource):
    name = "loop_caribbean"
    display_name = "Loop News"
    country = "tt"
    language = "en"
    category = "news"
    feeds = [
        ("https://tt.loopnews.com/rss.xml", "world"),
    ]
