"""Centralized source tier mapping.

Tiers control polling frequency:
  1 — high-frequency (major global wires)      ~5 min
  2 — medium-frequency (regional majors)        ~25 min
  3 — low-frequency (niche / aggregators)       ~60 min
"""

from __future__ import annotations

from typing import Final

SOURCE_TIER: Final[dict[str, int]] = {
    # ── Tier 1: global wires / top-traffic outlets ──────────
    "al_jazeera": 1,
    "bbc_news": 1,
    "guardian": 1,
    "tass": 1,
    # Social media (high-frequency updates)
    "reddit_worldnews": 1,
    "telegram_channels": 1,
    "youtube_channels": 1,
    "bluesky_jetstream": 1,
    "mastodon_news": 1,
    "hackernews": 1,
    # ── Tier 2: regional majors & specialist outlets ────────
    "abc_australia": 2,
    "reddit_technology": 2,
    "reddit_finance": 2,
    "reddit_science": 2,
    "lobsters": 2,
    "bangkok_post": 2,
    "cbc": 2,
    "china_daily": 2,
    "cna_singapore": 2,
    "cnbc": 2,
    "daily_sabah": 2,
    "dawn": 2,
    "deutsche_welle": 2,
    "dhaka_tribune": 2,
    "el_pais": 2,
    "financial_times": 2,
    "france24": 2,
    "jakarta_post": 2,
    "jerusalem_post": 2,
    "kyiv_independent": 2,
    "malay_mail": 2,
    "nation_africa": 2,
    "news24": 2,
    "nhk_world": 2,
    "npr": 2,
    "philippine_star": 2,
    "premium_times": 2,
    "rnz": 2,
    "swissinfo": 2,
    "tehran_times": 2,
    "times_of_india": 2,
    "vnexpress": 2,
    "yonhap": 2,
    # ── Tier 3: everything else (niche, Google News, etc.) ──
    # Not listed here → defaults to 3
}

VALID_TIERS = (1, 2, 3)

# Default polling intervals per tier (seconds).
DEFAULT_TIER_INTERVALS: Final[dict[int, int]] = {
    1: 300,   # 5 min
    2: 1500,  # 25 min
    3: 3600,  # 60 min
}


def resolve_tier(source_name: str) -> int:
    """Return the tier for a source name (1, 2, or 3)."""
    raw = SOURCE_TIER.get(source_name, 3)
    try:
        tier = int(raw)
    except (TypeError, ValueError):
        return 3
    return tier if tier in VALID_TIERS else 3
