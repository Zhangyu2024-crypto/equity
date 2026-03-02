#!/usr/bin/env python
"""Test all sources to verify they can fetch data successfully."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from app.sources.registry import discover_source_classes

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


async def test_source(source_class: type) -> dict[str, Any]:
    """Test a single source and return results."""
    source = source_class()
    result = {
        "name": source.name,
        "class": source_class.__name__,
        "module": source_class.__module__,
        "success": False,
        "items_count": 0,
        "error": None,
        "sample_title": None,
    }

    try:
        logger.info("Testing %s (%s)...", source.name, source_class.__name__)
        items = await source.fetch()
        result["success"] = True
        result["items_count"] = len(items)

        if items:
            result["sample_title"] = items[0].get("title", "")[:80]

        logger.info(
            "✓ %s: fetched %d items",
            source.name,
            len(items),
        )
    except Exception as exc:
        result["error"] = str(exc)
        logger.error("✗ %s: %s", source.name, exc)

    return result


async def main():
    """Test all discovered sources."""
    classes = discover_source_classes()

    # Group by category
    news_sources = [c for c in classes if "news" in c.__module__]
    social_sources = [c for c in classes if "social" in c.__module__]
    academic_sources = [c for c in classes if "academic" in c.__module__]

    print(f"\n{'='*80}")
    print(f"DISCOVERED SOURCES")
    print(f"{'='*80}")
    print(f"Total: {len(classes)}")
    print(f"  - News: {len(news_sources)}")
    print(f"  - Social: {len(social_sources)}")
    print(f"  - Academic: {len(academic_sources)}")
    print(f"{'='*80}\n")

    # Test a sample from each category
    test_samples = []

    # Sample news sources (test first 5)
    test_samples.extend(news_sources[:5])

    # All social sources
    test_samples.extend(social_sources)

    # All academic sources
    test_samples.extend(academic_sources)

    print(f"Testing {len(test_samples)} sources...\n")

    results = []
    for source_class in test_samples:
        result = await test_source(source_class)
        results.append(result)
        # Small delay to avoid rate limiting
        await asyncio.sleep(1)

    # Summary
    print(f"\n{'='*80}")
    print(f"TEST SUMMARY")
    print(f"{'='*80}")

    successful = [r for r in results if r["success"]]
    failed = [r for r in results if not r["success"]]

    print(f"Tested: {len(results)}")
    print(f"✓ Successful: {len(successful)}")
    print(f"✗ Failed: {len(failed)}")
    print(f"Success rate: {len(successful)/len(results)*100:.1f}%")

    if successful:
        print(f"\n{'─'*80}")
        print("SUCCESSFUL SOURCES:")
        print(f"{'─'*80}")
        for r in successful:
            sample = f" - {r['sample_title']}" if r['sample_title'] else ""
            print(f"✓ {r['name']:30s} ({r['items_count']:3d} items){sample}")

    if failed:
        print(f"\n{'─'*80}")
        print("FAILED SOURCES:")
        print(f"{'─'*80}")
        for r in failed:
            print(f"✗ {r['name']:30s} - {r['error']}")

    print(f"\n{'='*80}\n")

    # Detailed breakdown by category
    print("BREAKDOWN BY CATEGORY:")
    print(f"{'─'*80}")

    for category_name, sources in [
        ("News (sample)", [r for r in results if "news" in r["module"]]),
        ("Social Media", [r for r in results if "social" in r["module"]]),
        ("Academic", [r for r in results if "academic" in r["module"]]),
    ]:
        if sources:
            success_count = len([r for r in sources if r["success"]])
            total_items = sum(r["items_count"] for r in sources)
            print(f"\n{category_name}:")
            print(f"  Success: {success_count}/{len(sources)}")
            print(f"  Total items: {total_items}")


if __name__ == "__main__":
    asyncio.run(main())
