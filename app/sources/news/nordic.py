from __future__ import annotations

from app.sources.news._rss_base import RssSource


class TheLocalSESource(RssSource):
    name = "the_local_se"
    display_name = "The Local SE"
    country = "se"
    language = "en"
    category = "news"
    feeds = [
        ("https://www.thelocal.se/feed/", "world"),
    ]


class TheLocalDKSource(RssSource):
    name = "the_local_dk"
    display_name = "The Local DK"
    country = "dk"
    language = "en"
    category = "news"
    feeds = [
        ("https://www.thelocal.dk/feed/", "world"),
    ]


class TheLocalNOSource(RssSource):
    name = "the_local_no"
    display_name = "The Local NO"
    country = "no"
    language = "en"
    category = "news"
    feeds = [
        ("https://www.thelocal.no/feed/", "world"),
    ]


class HelsinkiTimesSource(RssSource):
    name = "helsinki_times"
    display_name = "Helsinki Times"
    country = "fi"
    language = "en"
    category = "news"
    feeds = [
        ("https://www.helsinkitimes.fi/feed", "world"),
    ]


class IcelandReviewSource(RssSource):
    name = "iceland_review"
    display_name = "Iceland Review"
    country = "is"
    language = "en"
    category = "news"
    feeds = [
        ("https://www.icelandreview.com/feed/", "world"),
    ]


class BalticTimesSource(RssSource):
    name = "baltic_times"
    display_name = "Baltic Times"
    country = "ee"
    language = "en"
    category = "news"
    feeds = [
        ("https://www.baltictimes.com/rss/", "world"),
    ]
