"""Runtime adapter for user-defined custom RSS sources.

Bridges database ``CustomSource`` rows into ``RssSource``-compatible instances
that the aggregator can poll alongside built-in sources.
"""

from __future__ import annotations

import json
import re
from typing import TYPE_CHECKING, Any
from urllib.parse import urlparse

from app.sources.news._rss_base import RssSource
from app.sources.news._tiering import VALID_TIERS

if TYPE_CHECKING:
    from app.models import CustomSource

_SOURCE_NAME_RE = re.compile(r"^[a-z0-9_]{3,64}$")


# ---------------------------------------------------------------------------
# Name helpers
# ---------------------------------------------------------------------------

def normalize_source_name(raw: str) -> str:
    """Normalize a raw string into a valid source slug."""
    name = re.sub(r"[^a-z0-9_]+", "_", (raw or "").strip().lower())
    name = re.sub(r"_+", "_", name).strip("_")
    return name


def is_valid_source_name(name: str) -> bool:
    return bool(_SOURCE_NAME_RE.fullmatch(name))


# ---------------------------------------------------------------------------
# Feed config helpers
# ---------------------------------------------------------------------------

def _is_http_url(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


MAX_FEEDS_PER_SOURCE = 20


def parse_feed_lines(raw: str, fallback_category: str = "general") -> list[tuple[str, str]]:
    """Parse user-entered feed text (one per line) into ``(url, category)`` pairs.

    Supports ``url | category`` delimiters.
    Lines starting with ``#`` are treated as comments.
    """
    fallback = (fallback_category or "general").strip().lower() or "general"
    if not raw or not raw.strip():
        return []

    seen: set[str] = set()
    feeds: list[tuple[str, str]] = []
    for line_no, raw_line in enumerate(raw.splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue

        if "|" in line:
            url_part, cat_part = line.split("|", 1)
        else:
            url_part, cat_part = line, ""

        url = url_part.strip()
        category = (cat_part.strip().lower() if cat_part.strip() else fallback) or fallback
        if not _is_http_url(url):
            raise ValueError(f"Invalid feed URL on line {line_no}: {url}")
        if url in seen:
            continue
        seen.add(url)
        feeds.append((url, category))

        if len(feeds) >= MAX_FEEDS_PER_SOURCE:
            raise ValueError(
                f"Maximum {MAX_FEEDS_PER_SOURCE} feeds per source allowed."
            )
    return feeds


def serialize_feeds(feeds: list[tuple[str, str]]) -> str:
    """Serialize ``(url, category)`` pairs into JSON for DB storage."""
    payload = [{"url": url, "category": cat or "general"} for url, cat in feeds]
    return json.dumps(payload, ensure_ascii=True)


def deserialize_feeds(raw: str) -> list[tuple[str, str]]:
    """Deserialize DB JSON back into ``(url, category)`` pairs."""
    if not raw:
        return []
    try:
        payload = json.loads(raw)
    except (TypeError, json.JSONDecodeError):
        return []
    if not isinstance(payload, list):
        return []

    seen: set[str] = set()
    feeds: list[tuple[str, str]] = []
    for entry in payload:
        url = ""
        category = "general"

        if isinstance(entry, dict):
            url = str(entry.get("url") or "").strip()
            category = str(entry.get("category") or "general").strip().lower() or "general"
        elif isinstance(entry, str):
            url = entry.strip()

        if not url or not _is_http_url(url):
            continue
        if url in seen:
            continue
        seen.add(url)
        feeds.append((url, category))
    return feeds


def feeds_to_text(feeds: list[tuple[str, str]]) -> str:
    """Convert ``(url, category)`` pairs back to user-friendly text."""
    return "\n".join(f"{url} | {cat}" for url, cat in feeds)


# ---------------------------------------------------------------------------
# Runtime adapter
# ---------------------------------------------------------------------------

class CustomRssSource(RssSource):
    """Runtime adapter that maps a persisted CustomSource row to RssSource."""

    is_custom: bool = True

    def __init__(
        self,
        *,
        name: str,
        display_name: str,
        country: str,
        language: str,
        category: str,
        feeds: list[tuple[str, str]],
        tier: int,
    ) -> None:
        clean_name = normalize_source_name(name)
        if not is_valid_source_name(clean_name):
            raise ValueError(
                "Invalid source name. Use lowercase letters, digits, underscore (3-64 chars)."
            )
        normalized_cat = (str(category or "general").strip().lower()) or "general"
        normalized_feeds = [
            (str(url).strip(), (str(fc or normalized_cat).strip().lower()) or normalized_cat)
            for url, fc in feeds
            if str(url).strip()
        ]
        if not normalized_feeds:
            raise ValueError("Custom source must contain at least one valid feed URL.")

        # Set instance attributes before calling super().__init__()
        # which normalizes country/language.
        self.name = clean_name
        self.display_name = str(display_name or clean_name).strip() or clean_name
        self.country = country
        self.language = language
        self.category = normalized_cat
        self.feeds = normalized_feeds

        super().__init__()

        # Override tier after super().__init__ which calls resolve_tier
        self.tier = tier if tier in VALID_TIERS else 3
        self.is_custom = True

    @classmethod
    def from_model(cls, row: CustomSource) -> CustomRssSource:
        """Construct a runtime source from a database row."""
        feeds = deserialize_feeds(row.feed_config)
        if not feeds:
            raise ValueError(f"Custom source '{row.name}' has no valid feeds.")
        return cls(
            name=row.name,
            display_name=row.display_name,
            country=row.country,
            language=row.language,
            category=row.category,
            feeds=feeds,
            tier=row.tier,
        )
