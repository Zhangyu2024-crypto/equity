"""Cross-subscription deduplication logic.

When multiple subscriptions belonging to the same user match the same article,
only the link with the highest relevance_score is kept.  Content-level dedup
uses the existing ``content_hash`` column to detect different sources reporting
the same story.
"""

from __future__ import annotations

from typing import Any


def dedup_cross_subscription(
    rows: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Keep only the highest-scored link per article_id.

    *rows* is a flat list of dicts each containing at least
    ``article_id`` and ``relevance_score``.  Returns a new list with
    duplicates removed (highest score wins).
    """
    best: dict[int, dict[str, Any]] = {}
    for row in rows:
        aid = int(row["article_id"])
        score = float(row.get("relevance_score") or 0.0)
        existing = best.get(aid)
        if existing is None or score > float(existing.get("relevance_score") or 0.0):
            best[aid] = row
    return list(best.values())


def dedup_by_content_hash(
    articles: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Remove articles that share the same non-null ``content_hash``.

    Among duplicates the first occurrence (usually highest-ranked) is kept.
    """
    seen_hashes: set[str] = set()
    result: list[dict[str, Any]] = []
    for article in articles:
        h = article.get("content_hash")
        if h:
            if h in seen_hashes:
                continue
            seen_hashes.add(h)
        result.append(article)
    return result
