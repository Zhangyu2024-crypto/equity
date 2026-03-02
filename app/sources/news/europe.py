from __future__ import annotations

from app.sources.news._rss_base import RssSource


class ElPaisSource(RssSource):
    name = "el_pais"
    display_name = "El País"
    country = "es"
    language = "en"
    category = "news"
    feeds = [
        ("https://feeds.elpais.com/mrss-s/pages/ep/site/english.elpais.com/portada", "world"),
    ]


class SwissinfoSource(RssSource):
    name = "swissinfo"
    display_name = "Swissinfo"
    country = "ch"
    language = "en"
    category = "news"
    feeds = [
        ("https://www.swissinfo.ch/eng/rss/top-news", "world"),
    ]


class TheLocalSource(RssSource):
    name = "the_local_eu"
    display_name = "The Local"
    country = "eu"
    language = "en"
    category = "news"
    feeds = [
        ("https://www.thelocal.com/feed/", "world"),
    ]
