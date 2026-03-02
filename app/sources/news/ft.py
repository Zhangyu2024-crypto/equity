from __future__ import annotations

from app.sources.news._rss_base import RssSource


class FinancialTimesSource(RssSource):
    name = "financial_times"
    display_name = "Financial Times"
    country = "uk"
    language = "en"
    category = "news"
    feeds = [
        ("https://www.ft.com/world?format=rss", "world"),
    ]
