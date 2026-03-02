from __future__ import annotations

from app.sources.news._rss_base import RssSource


class KyivIndependentSource(RssSource):
    name = "kyiv_independent"
    display_name = "Kyiv Independent"
    country = "ua"
    language = "en"
    category = "news"
    feeds = [
        ("https://kyivindependent.com/feed/", "world"),
    ]


class PolandInSource(RssSource):
    name = "poland_in"
    display_name = "Poland In"
    country = "pl"
    language = "en"
    category = "news"
    feeds = [
        ("https://polandin.com/rss", "world"),
    ]


class PragueMonitorSource(RssSource):
    name = "prague_monitor"
    display_name = "Prague Monitor"
    country = "cz"
    language = "en"
    category = "news"
    feeds = [
        ("https://praguemonitor.com/feed", "world"),
    ]


class BalkanInsightSource(RssSource):
    name = "balkan_insight"
    display_name = "Balkan Insight"
    country = "rs"
    language = "en"
    category = "news"
    feeds = [
        ("https://balkaninsight.com/feed/", "world"),
    ]


class RomaniaInsiderSource(RssSource):
    name = "romania_insider"
    display_name = "Romania Insider"
    country = "ro"
    language = "en"
    category = "news"
    feeds = [
        ("https://www.romania-insider.com/feed", "world"),
    ]


class HungaryTodaySource(RssSource):
    name = "hungary_today"
    display_name = "Hungary Today"
    country = "hu"
    language = "en"
    category = "news"
    feeds = [
        ("https://hungarytoday.hu/feed/", "world"),
    ]
