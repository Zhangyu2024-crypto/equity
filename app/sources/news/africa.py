from __future__ import annotations

from app.sources.news._rss_base import RssSource


class News24Source(RssSource):
    name = "news24"
    display_name = "News24"
    country = "za"
    language = "en"
    category = "news"
    feeds = [
        ("https://feeds.24.com/articles/news24/TopStories/rss", "world"),
    ]


class PremiumTimesSource(RssSource):
    name = "premium_times"
    display_name = "Premium Times"
    country = "ng"
    language = "en"
    category = "news"
    feeds = [
        ("https://www.premiumtimesng.com/feed", "world"),
    ]


class NationAfricaSource(RssSource):
    name = "nation_africa"
    display_name = "Nation Africa"
    country = "ke"
    language = "en"
    category = "news"
    feeds = [
        ("https://nation.africa/service/rss/feed", "world"),
    ]
