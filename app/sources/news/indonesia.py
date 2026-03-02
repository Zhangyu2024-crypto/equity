from __future__ import annotations

from app.sources.news._rss_base import RssSource


class JakartaPostSource(RssSource):
    name = "jakarta_post"
    display_name = "Jakarta Post"
    country = "id"
    language = "en"
    category = "news"
    feeds = [
        ("https://www.thejakartapost.com/feed", "world"),
    ]
