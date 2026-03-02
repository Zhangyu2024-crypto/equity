"""Comprehensive region mapping for country codes.

Maps ISO-style country codes to human-readable region names and provides
helpers for grouping and filtering.
"""

from __future__ import annotations

from typing import Optional

# ── Region definitions ────────────────────────────────────────────────
# Each region has: (display_name, emoji, sort_order)
REGIONS: dict[str, tuple[str, str, int]] = {
    "east_asia":        ("East Asia",        "🌏", 10),
    "southeast_asia":   ("Southeast Asia",   "🌴", 11),
    "south_asia":       ("South Asia",       "🕌", 12),
    "central_asia":     ("Central Asia",     "🏔️", 13),
    "middle_east":      ("Middle East",      "☪️", 14),
    "north_america":    ("North America",    "🗽", 20),
    "latin_america":    ("Latin America",    "💃", 21),
    "caribbean":        ("Caribbean",        "🏝️", 22),
    "western_europe":   ("Western Europe",   "🏰", 30),
    "northern_europe":  ("Northern Europe",  "❄️", 31),
    "eastern_europe":   ("Eastern Europe",   "🏛️", 32),
    "southern_europe":  ("Southern Europe",  "🌞", 33),
    "africa_west":      ("West Africa",      "🌍", 40),
    "africa_east":      ("East Africa",      "🌍", 41),
    "africa_south":     ("Southern Africa",  "🌍", 42),
    "africa_north":     ("North Africa",     "🌍", 43),
    "oceania":          ("Oceania",          "🦘", 50),
    "international":    ("International",    "🌐", 60),
}

# ── Country → Region mapping ─────────────────────────────────────────
COUNTRY_TO_REGION: dict[str, str] = {
    # East Asia
    "cn": "east_asia",
    "jp": "east_asia",
    "kr": "east_asia",
    "tw": "east_asia",
    "mn": "east_asia",
    "hk": "east_asia",
    "mo": "east_asia",

    # Southeast Asia
    "sg": "southeast_asia",
    "id": "southeast_asia",
    "th": "southeast_asia",
    "vn": "southeast_asia",
    "ph": "southeast_asia",
    "my": "southeast_asia",
    "mm": "southeast_asia",
    "kh": "southeast_asia",
    "la": "southeast_asia",
    "bn": "southeast_asia",
    "tl": "southeast_asia",

    # South Asia
    "in": "south_asia",
    "pk": "south_asia",
    "bd": "south_asia",
    "lk": "south_asia",
    "np": "south_asia",
    "af": "south_asia",

    # Central Asia
    "kz": "central_asia",
    "uz": "central_asia",
    "tm": "central_asia",
    "kg": "central_asia",
    "tj": "central_asia",

    # Middle East
    "sa": "middle_east",
    "ae": "middle_east",
    "il": "middle_east",
    "tr": "middle_east",
    "ir": "middle_east",
    "iq": "middle_east",
    "jo": "middle_east",
    "lb": "middle_east",
    "sy": "middle_east",
    "ye": "middle_east",
    "om": "middle_east",
    "kw": "middle_east",
    "bh": "middle_east",
    "qa": "middle_east",
    "ps": "middle_east",

    # North America
    "us": "north_america",
    "ca": "north_america",
    "mx": "north_america",

    # Latin America
    "br": "latin_america",
    "ar": "latin_america",
    "co": "latin_america",
    "cl": "latin_america",
    "pe": "latin_america",
    "ve": "latin_america",
    "ec": "latin_america",
    "bo": "latin_america",
    "py": "latin_america",
    "uy": "latin_america",
    "cr": "latin_america",
    "pa": "latin_america",
    "gt": "latin_america",
    "hn": "latin_america",
    "sv": "latin_america",
    "ni": "latin_america",

    # Caribbean
    "jm": "caribbean",
    "tt": "caribbean",
    "ht": "caribbean",
    "do": "caribbean",
    "cu": "caribbean",
    "bb": "caribbean",
    "bs": "caribbean",
    "pr": "caribbean",

    # Western Europe
    "uk": "western_europe",
    "gb": "western_europe",
    "fr": "western_europe",
    "de": "western_europe",
    "nl": "western_europe",
    "be": "western_europe",
    "at": "western_europe",
    "ch": "western_europe",
    "lu": "western_europe",
    "ie": "western_europe",
    "eu": "western_europe",

    # Northern Europe
    "se": "northern_europe",
    "no": "northern_europe",
    "dk": "northern_europe",
    "fi": "northern_europe",
    "is": "northern_europe",
    "ee": "northern_europe",
    "lv": "northern_europe",
    "lt": "northern_europe",

    # Eastern Europe
    "ru": "eastern_europe",
    "ua": "eastern_europe",
    "pl": "eastern_europe",
    "cz": "eastern_europe",
    "sk": "eastern_europe",
    "hu": "eastern_europe",
    "ro": "eastern_europe",
    "bg": "eastern_europe",
    "rs": "eastern_europe",
    "hr": "eastern_europe",
    "si": "eastern_europe",
    "ba": "eastern_europe",
    "me": "eastern_europe",
    "mk": "eastern_europe",
    "al": "eastern_europe",
    "md": "eastern_europe",
    "by": "eastern_europe",
    "ge": "eastern_europe",
    "am": "eastern_europe",
    "az": "eastern_europe",

    # Southern Europe
    "es": "southern_europe",
    "it": "southern_europe",
    "pt": "southern_europe",
    "gr": "southern_europe",
    "mt": "southern_europe",
    "cy": "southern_europe",

    # West Africa
    "ng": "africa_west",
    "gh": "africa_west",
    "sn": "africa_west",
    "ci": "africa_west",
    "ml": "africa_west",
    "bf": "africa_west",
    "ne": "africa_west",
    "gn": "africa_west",

    # East Africa
    "ke": "africa_east",
    "et": "africa_east",
    "tz": "africa_east",
    "ug": "africa_east",
    "rw": "africa_east",
    "sd": "africa_east",
    "so": "africa_east",

    # Southern Africa
    "za": "africa_south",
    "bw": "africa_south",
    "zw": "africa_south",
    "mz": "africa_south",
    "na": "africa_south",
    "zm": "africa_south",
    "mw": "africa_south",

    # North Africa
    "eg": "africa_north",
    "ma": "africa_north",
    "dz": "africa_north",
    "tn": "africa_north",
    "ly": "africa_north",

    # Oceania
    "au": "oceania",
    "nz": "oceania",
    "fj": "oceania",
    "pg": "oceania",

    # International
    "intl": "international",
}


def get_region(country_code: str) -> str:
    """Return the region key for a country code, defaulting to 'international'."""
    return COUNTRY_TO_REGION.get(country_code.strip().lower(), "international")


def get_region_display(region_key: str) -> tuple[str, str]:
    """Return (display_name, emoji) for a region key."""
    info = REGIONS.get(region_key)
    if info:
        return info[0], info[1]
    return region_key.replace("_", " ").title(), "🌐"


def get_region_sort_order(region_key: str) -> int:
    """Return sort order for a region key."""
    info = REGIONS.get(region_key)
    return info[2] if info else 99


def get_countries_for_region(region_key: str) -> list[str]:
    """Return country codes belonging to a region."""
    return [cc for cc, rk in COUNTRY_TO_REGION.items() if rk == region_key]


def get_all_regions() -> list[tuple[str, str, str]]:
    """Return all regions as (key, display_name, emoji) sorted by sort_order."""
    return [
        (key, info[0], info[1])
        for key, info in sorted(REGIONS.items(), key=lambda x: x[1][2])
    ]
