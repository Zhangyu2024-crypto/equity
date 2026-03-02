from __future__ import annotations

from app.sources.news._rss_base import RssSource


class MalayMailSource(RssSource):
    name = "malay_mail"
    display_name = "Malay Mail"
    country = "my"
    language = "en"
    category = "news"
    feeds = [
        ("https://www.malaymail.com/feed/rss/malaysia", "world"),
    ]
