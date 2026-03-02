from __future__ import annotations

from app.sources.news._rss_base import RssSource


class EgyptTodaySource(RssSource):
    name = "egypt_today"
    display_name = "Egypt Today"
    country = "eg"
    language = "en"
    category = "news"
    feeds = [
        ("https://www.egypttoday.com/RSS/1", "world"),
    ]
