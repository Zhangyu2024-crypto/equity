from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Any

import httpx

from app.sources.social._social_base import SocialSource

logger = logging.getLogger(__name__)


class HackerNewsSource(SocialSource):
    """Hacker News source via official Firebase API."""

    name = "hackernews"
    platform = "hackernews"
    country = "xx"
    language = "en"
    category = "technology"

    _API_BASE = "https://hacker-news.firebaseio.com/v0"
    _ITEM_LIMIT = 50  # Fetch top 50 stories

    async def fetch(self) -> list[dict[str, Any]]:
        cursor = await self._load_cursor()
        last_seen_id = cursor.get("last_id", 0)

        items: list[dict[str, Any]] = []

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            # Get top stories
            resp = await self._get(client, f"{self._API_BASE}/topstories.json")
            story_ids = resp.json()[:self._ITEM_LIMIT]

            # Fetch story details in batches
            tasks = [self._fetch_story(client, story_id) for story_id in story_ids]
            stories = await asyncio.gather(*tasks, return_exceptions=True)

            max_id = last_seen_id
            for story in stories:
                if isinstance(story, Exception):
                    logger.warning("%s: failed to fetch story: %s", self.name, story)
                    continue
                if story and story.get("id", 0) > last_seen_id:
                    items.append(story)
                    if story["id"] > max_id:
                        max_id = story["id"]

        # Update cursor
        if max_id > last_seen_id:
            await self._save_cursor({"last_id": max_id})

        return self.inject_platform(items)

    async def _fetch_story(
        self, client: httpx.AsyncClient, story_id: int,
    ) -> dict[str, Any] | None:
        """Fetch a single story from HN API."""
        try:
            resp = await self._get(client, f"{self._API_BASE}/item/{story_id}.json")
            data = resp.json()
        except Exception as exc:
            logger.warning("%s: failed to fetch story %d: %s", self.name, story_id, exc)
            return None

        if not data or data.get("type") != "story":
            return None

        title = (data.get("title") or "").strip()
        url = data.get("url") or f"https://news.ycombinator.com/item?id={story_id}"

        if not title:
            return None

        # Extract engagement
        engagement = {
            "score": data.get("score", 0),
            "comments": data.get("descendants", 0),
        }

        # Convert Unix timestamp to datetime
        published_at = None
        if data.get("time"):
            published_at = datetime.fromtimestamp(data["time"], tz=timezone.utc)

        return {
            "agency": "Hacker News",
            "category": self.category,
            "title": title,
            "url": url,
            "summary": data.get("text"),  # Some stories have text
            "content_text": data.get("text"),
            "published_at": published_at,
            "content_hash": self.content_hash(title),
            "platform_item_id": str(story_id),
            "author_id": data.get("by", ""),
            "author_name": data.get("by", ""),
            "author_handle": f"@{data.get('by', '')}",
            "engagement_json": json.dumps(engagement),
        }
