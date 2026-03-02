from __future__ import annotations

from app.sources.news._rss_base import RssSource


class BrookingsSource(RssSource):
    """Brookings Institution - US think tank."""

    name = "brookings"
    display_name = "Brookings Institution"
    country = "us"
    language = "en"
    category = "politics"

    feeds = [
        ("https://www.brookings.edu/feed/", "politics"),
    ]


class CFRSource(RssSource):
    """Council on Foreign Relations - US think tank."""

    name = "cfr"
    display_name = "Council on Foreign Relations"
    country = "us"
    language = "en"
    category = "world"

    feeds = [
        ("https://www.cfr.org/rss/feed/blog", "world"),
        ("https://www.cfr.org/rss/feed/analysis", "world"),
    ]


class CarnegieSource(RssSource):
    """Carnegie Endowment for International Peace."""

    name = "carnegie"
    display_name = "Carnegie Endowment"
    country = "us"
    language = "en"
    category = "world"

    feeds = [
        ("https://carnegieendowment.org/feeds/all", "world"),
    ]


class ChathamHouseSource(RssSource):
    """Chatham House - UK think tank."""

    name = "chatham_house"
    display_name = "Chatham House"
    country = "gb"
    language = "en"
    category = "world"

    feeds = [
        ("https://www.chathamhouse.org/rss/all", "world"),
    ]


class CenterStrategicSource(RssSource):
    """Center for Strategic and International Studies (CSIS)."""

    name = "csis"
    display_name = "CSIS"
    country = "us"
    language = "en"
    category = "world"

    feeds = [
        ("https://www.csis.org/analysis/feed", "world"),
    ]


class RandCorporationSource(RssSource):
    """RAND Corporation - US research organization."""

    name = "rand"
    display_name = "RAND Corporation"
    country = "us"
    language = "en"
    category = "politics"

    feeds = [
        ("https://www.rand.org/pubs.xml", "politics"),
    ]


class AtlanticCouncilSource(RssSource):
    """Atlantic Council - international affairs think tank."""

    name = "atlantic_council"
    display_name = "Atlantic Council"
    country = "us"
    language = "en"
    category = "world"

    feeds = [
        ("https://www.atlanticcouncil.org/feed/", "world"),
    ]


class HeritageFundSource(RssSource):
    """Heritage Foundation - conservative US think tank."""

    name = "heritage"
    display_name = "Heritage Foundation"
    country = "us"
    language = "en"
    category = "politics"

    feeds = [
        ("https://www.heritage.org/rss.xml", "politics"),
    ]


class CatoInstituteSource(RssSource):
    """Cato Institute - libertarian think tank."""

    name = "cato"
    display_name = "Cato Institute"
    country = "us"
    language = "en"
    category = "politics"

    feeds = [
        ("https://www.cato.org/rss/commentary", "politics"),
    ]


class PetersonInstituteSource(RssSource):
    """Peterson Institute for International Economics."""

    name = "piie"
    display_name = "Peterson Institute"
    country = "us"
    language = "en"
    category = "business"

    feeds = [
        ("https://www.piie.com/rss/research.xml", "business"),
    ]


class BruegelSource(RssSource):
    """Bruegel - European economic think tank."""

    name = "bruegel"
    display_name = "Bruegel"
    country = "eu"
    language = "en"
    category = "business"

    feeds = [
        ("https://www.bruegel.org/rss.xml", "business"),
    ]


class ChinaPowerSource(RssSource):
    """China Power Project - CSIS initiative."""

    name = "china_power"
    display_name = "China Power"
    country = "us"
    language = "en"
    category = "world"

    feeds = [
        ("https://chinapower.csis.org/feed/", "world"),
    ]
