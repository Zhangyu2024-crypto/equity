from __future__ import annotations

from app.sources.news._rss_base import RssSource


class BuenosAiresTimesSource(RssSource):
    name = "buenos_aires_times"
    display_name = "Buenos Aires Times"
    country = "ar"
    language = "en"
    category = "news"
    feeds = [
        ("https://www.batimes.com.ar/feed", "world"),
    ]


class MexicoNewsDailySource(RssSource):
    name = "mexico_news_daily"
    display_name = "Mexico News Daily"
    country = "mx"
    language = "en"
    category = "news"
    feeds = [
        ("https://mexiconewsdaily.com/feed/", "world"),
    ]
