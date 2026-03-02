from __future__ import annotations

import asyncio
import logging
from typing import Any

import feedparser
import httpx

from app.sources.base import BaseSource
from app.sources.news._tiering import resolve_tier

logger = logging.getLogger(__name__)


class RssSource(BaseSource):
    """Shared base for multi-feed RSS news sources.

    Subclasses declare *feeds* (a list of ``(url, category)`` pairs) and
    *display_name*.  The ``fetch()`` implementation pulls every feed
    concurrently, parses with ``feedparser``, and deduplicates by URL.
    """

    display_name: str = "RSS"
    feeds: list[tuple[str, str]] = []
    tier: int = 3  # default; overridden by _tiering mapping

    def __init__(self) -> None:
        super().__init__()
        self.tier = resolve_tier(self.name)

    async def fetch(self) -> list[dict[str, Any]]:
        if not self.feeds:
            return []

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            results = await asyncio.gather(
                *(self._fetch_feed(client, url, cat) for url, cat in self.feeds),
                return_exceptions=True,
            )

        merged: list[dict[str, Any]] = []
        for idx, result in enumerate(results):
            if isinstance(result, Exception):
                logger.warning(
                    "%s: feed %s failed: %s",
                    self.name, self.feeds[idx][0], result,
                )
                continue
            merged.extend(result)

        # Deduplicate by URL within this source.
        seen: dict[str, dict[str, Any]] = {}
        for article in merged:
            url = article.get("url")
            if url and url not in seen:
                seen[url] = article
        return list(seen.values())

    # ------------------------------------------------------------------

    async def _fetch_feed(
        self,
        client: httpx.AsyncClient,
        url: str,
        category: str,
    ) -> list[dict[str, Any]]:
        resp = await self._get(client, url)
        return self._parse_rss(resp.content, category=category)

    def _parse_rss(self, content: bytes, category: str) -> list[dict[str, Any]]:
        feed = feedparser.parse(content)
        articles: list[dict[str, Any]] = []
        for entry in feed.entries:
            title = (getattr(entry, "title", "") or "").strip()
            link = (getattr(entry, "link", "") or "").strip()
            if not title or not link:
                continue

            summary = self.clean_html(getattr(entry, "summary", None))
            published = self.parse_datetime(
                getattr(entry, "published", None)
                or getattr(entry, "updated", None)
            )

            articles.append({
                "agency": self.display_name,
                "category": category or self.category,
                "title": title,
                "url": link,
                "summary": summary,
                "published_at": published,
                "content_hash": self.content_hash(f"{title}|{summary or ''}"),
            })
        return articles
