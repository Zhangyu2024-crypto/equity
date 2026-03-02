from __future__ import annotations

import asyncio
import logging
from typing import Any

import feedparser
import httpx

from app.sources.social._social_base import SocialSource

logger = logging.getLogger(__name__)


class YouTubeSource(SocialSource):
    """YouTube channel source via public Atom RSS feeds (no API key required)."""

    name = "youtube_channels"
    platform = "youtube"
    country = "xx"
    language = "en"
    category = "news"

    # (channel_id, display_name, category)
    channels: list[tuple[str, str, str]] = [
        ("UC16niRr50-MSBwiO3YDb3RA", "BBC News", "world"),
        ("UCNye-wNBqNL5ZzHSJj3l8Bg", "Al Jazeera English", "world"),
        ("UCupvZG-5ko_eiXAupbDfxWw", "CNN", "world"),
        ("UChqUTb7kYRX8-EiaN3XFrSQ", "Reuters", "world"),
        ("UCoMdktPbSTixAyNGwb-UYkQ", "Sky News", "world"),
        ("UC52X5wxOL_s5yw0dQk7NtgA", "Associated Press", "world"),
    ]

    _FEED_URL = "https://www.youtube.com/feeds/videos.xml"

    async def fetch(self) -> list[dict[str, Any]]:
        if not self.channels:
            return []

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            results = await asyncio.gather(
                *(
                    self._fetch_channel(client, cid, name, cat)
                    for cid, name, cat in self.channels
                ),
                return_exceptions=True,
            )

        merged: list[dict[str, Any]] = []
        for idx, result in enumerate(results):
            if isinstance(result, Exception):
                logger.warning(
                    "%s: channel %s failed: %s",
                    self.name, self.channels[idx][1], result,
                )
                continue
            merged.extend(result)

        # Deduplicate by URL within this source.
        seen: dict[str, dict[str, Any]] = {}
        for item in merged:
            url = item.get("url")
            if url and url not in seen:
                seen[url] = item

        return self.inject_platform(list(seen.values()))

    async def _fetch_channel(
        self,
        client: httpx.AsyncClient,
        channel_id: str,
        display_name: str,
        category: str,
    ) -> list[dict[str, Any]]:
        resp = await self._get(
            client, self._FEED_URL, params={"channel_id": channel_id},
        )
        feed = feedparser.parse(resp.content)

        items: list[dict[str, Any]] = []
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

            items.append({
                "agency": display_name,
                "category": category or self.category,
                "title": title,
                "url": link,
                "summary": summary,
                "published_at": published,
                "content_hash": self.content_hash(f"{title}|{summary or ''}"),
            })

        return items
