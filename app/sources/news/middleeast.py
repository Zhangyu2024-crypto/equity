from __future__ import annotations

from app.sources.news._rss_base import RssSource


class JerusalemPostSource(RssSource):
    name = "jerusalem_post"
    display_name = "Jerusalem Post"
    country = "il"
    language = "en"
    category = "news"
    feeds = [
        ("https://www.jpost.com/rss/rssfeedsfrontpage.aspx", "world"),
    ]


class DailySabahSource(RssSource):
    name = "daily_sabah"
    display_name = "Daily Sabah"
    country = "tr"
    language = "en"
    category = "news"
    feeds = [
        ("https://www.dailysabah.com/rssFeed/Home", "world"),
    ]
