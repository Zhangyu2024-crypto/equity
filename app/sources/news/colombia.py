from __future__ import annotations

from app.sources.news._rss_base import RssSource


class ColombiaReportsSource(RssSource):
    name = "colombia_reports"
    display_name = "Colombia Reports"
    country = "co"
    language = "en"
    category = "news"
    feeds = [
        ("https://colombiareports.com/feed/", "world"),
    ]
