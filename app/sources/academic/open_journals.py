from __future__ import annotations

from app.sources.news._rss_base import RssSource


class PlosSource(RssSource):
    """PLOS (Public Library of Science) open access journals."""

    name = "plos"
    display_name = "PLOS"
    country = "intl"
    language = "en"
    category = "science"

    feeds = [
        ("https://journals.plos.org/plosone/feed/atom", "science"),
        ("https://journals.plos.org/plosbiology/feed/atom", "science"),
        ("https://journals.plos.org/plosmedicine/feed/atom", "science"),
        ("https://journals.plos.org/plosgenetics/feed/atom", "science"),
        ("https://journals.plos.org/ploscompbiol/feed/atom", "science"),
    ]


class PeerJSource(RssSource):
    """PeerJ open access journal."""

    name = "peerj"
    display_name = "PeerJ"
    country = "intl"
    language = "en"
    category = "science"

    feeds = [
        ("https://peerj.com/articles/index.rss", "science"),
    ]


class ElifeSource(RssSource):
    """eLife open access journal."""

    name = "elife"
    display_name = "eLife"
    country = "intl"
    language = "en"
    category = "science"

    feeds = [
        ("https://elifesciences.org/rss/recent.xml", "science"),
    ]


class BioRxivSource(RssSource):
    """bioRxiv preprint server."""

    name = "biorxiv"
    display_name = "bioRxiv"
    country = "intl"
    language = "en"
    category = "science"

    feeds = [
        ("https://connect.biorxiv.org/biorxiv_xml.php?subject=all", "science"),
    ]


class MedRxivSource(RssSource):
    """medRxiv preprint server for health sciences."""

    name = "medrxiv"
    display_name = "medRxiv"
    country = "intl"
    language = "en"
    category = "science"

    feeds = [
        ("https://connect.medrxiv.org/medrxiv_xml.php?subject=all", "science"),
    ]


class FrontiersSource(RssSource):
    """Frontiers open access journals."""

    name = "frontiers"
    display_name = "Frontiers"
    country = "intl"
    language = "en"
    category = "science"

    feeds = [
        ("https://www.frontiersin.org/articles/most-viewed/rss", "science"),
    ]


class BMCSource(RssSource):
    """BMC (BioMed Central) open access journals."""

    name = "bmc"
    display_name = "BMC"
    country = "intl"
    language = "en"
    category = "science"

    feeds = [
        ("https://www.biomedcentral.com/bmcbiol/articles/most-recent/rss.xml", "science"),
        ("https://www.biomedcentral.com/bmcmed/articles/most-recent/rss.xml", "science"),
    ]


class SpringerNatureSource(RssSource):
    """Springer Nature open access articles."""

    name = "springer_nature_oa"
    display_name = "Springer Nature OA"
    country = "intl"
    language = "en"
    category = "science"

    feeds = [
        ("https://www.nature.com/subjects/biological-sciences.rss", "science"),
        ("https://www.nature.com/subjects/chemistry.rss", "science"),
        ("https://www.nature.com/subjects/physics.rss", "science"),
    ]

