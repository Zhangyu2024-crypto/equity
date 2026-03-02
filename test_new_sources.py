#!/usr/bin/env python
"""Test newly added sources."""
from __future__ import annotations

import asyncio
import sys
from typing import Any

from app.sources.social.hackernews import HackerNewsSource
from app.sources.social.lobsters import LobstersSource
from app.sources.social.reddit_technology import RedditTechnologySource
from app.sources.social.reddit_finance import RedditFinanceSource
from app.sources.social.reddit_science import RedditScienceSource
from app.sources.thinktanks import (
    BrookingsSource,
    CFRSource,
    CarnegieSource,
    ChathamHouseSource,
)


async def test_source(source_class: type) -> dict[str, Any]:
    """Test a single source."""
    source = source_class()
    try:
        items = await source.fetch()
        return {
            "name": source.name,
            "success": True,
            "items_count": len(items),
            "sample_title": items[0].get("title", "")[:80] if items else None,
        }
    except Exception as exc:
        return {
            "name": source.name,
            "success": False,
            "error": str(exc)[:200],
        }


async def main():
    """Test all new sources."""
    sources = [
        # Social
        HackerNewsSource,
        LobstersSource,
        RedditTechnologySource,
        RedditFinanceSource,
        RedditScienceSource,
        # Think tanks
        BrookingsSource,
        CFRSource,
        CarnegieSource,
        ChathamHouseSource,
    ]

    print(f"Testing {len(sources)} new sources...\n")

    tasks = [test_source(src) for src in sources]
    results = await asyncio.gather(*tasks)

    success_count = sum(1 for r in results if r["success"])
    total_items = sum(r.get("items_count", 0) for r in results if r["success"])

    print("Results:")
    print("-" * 80)
    for result in results:
        status = "✓" if result["success"] else "✗"
        name = result["name"]
        if result["success"]:
            count = result["items_count"]
            sample = result["sample_title"] or "N/A"
            print(f"{status} {name:30} {count:3} items | {sample}")
        else:
            error = result["error"]
            print(f"{status} {name:30} ERROR: {error}")

    print("-" * 80)
    print(f"Success: {success_count}/{len(sources)} ({success_count*100//len(sources)}%)")
    print(f"Total items: {total_items}")

    return 0 if success_count == len(sources) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
