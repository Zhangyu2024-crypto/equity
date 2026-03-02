from __future__ import annotations

from app.sources.news._rss_base import RssSource


class TimesOfIndiaSource(RssSource):
    name = "times_of_india"
    display_name = "Times of India"
    country = "in"
    language = "en"
    category = "news"
    feeds = [
        ("https://timesofindia.indiatimes.com/rssfeedstopstories.cms", "world"),
        ("https://timesofindia.indiatimes.com/rssfeeds/1898055.cms", "business"),
        ("https://timesofindia.indiatimes.com/rssfeeds/66949542.cms", "technology"),
    ]
