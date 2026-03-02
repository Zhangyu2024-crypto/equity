from __future__ import annotations

import json
import logging
from typing import Any

import httpx

from app.sources.social._social_base import SocialSource

logger = logging.getLogger(__name__)


class LobstersSource(SocialSource):
    """Lobsters source via JSON API."""

    name = "lobsters"
    platform = "lobsters"
    country = "xx"
    language = "en"
    category = "technology"

    _API_URL = "https://lobste.rs/hottest.json"
    _LIMIT = 50

    async def fetch(self) -> list[dict[str, Any]]:
        cursor = await self._load_cursor()
        last_seen_id = cursor.get("last_short_id", "")

        items: list[dict[str, Any]] = []

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            try:
                resp = await self._get(client, self._API_URL)
                stories = resp.json()
            except Exception as exc:
                logger.warning("%s: failed to fetch stories: %s", self.name, exc)
                return []

            max_short_id = last_seen_id
            for story in stories[:self._LIMIT]:
                short_id = story.get("short_id", "")
                if not short_id:
                    continue

                # Skip if already seen
                if short_id == last_seen_id:
                    break

                item = self._parse_story(story)
                if item:
                    items.append(item)
                    # Lobsters short_id is lexicographically sortable
                    if short_id > max_short_id:
                        max_short_id = short_id

        # Update cursor
        if max_short_id > last_seen_id:
            await self._save_cursor({"last_short_id": max_short_id})

        return self.inject_platform(items)

    def _parse_story(self, story: dict[str, Any]) -> dict[str, Any] | None:
        """Parse a Lobsters story."""
        title = (story.get("title") or "").strip()
        url = story.get("url") or story.get("short_id_url", "")
        short_id = story.get("short_id", "")

        if not title or not short_id:
            return None

        # Extract engagement
        engagement = {
            "score": story.get("score", 0),
            "comments": story.get("comment_count", 0),
        }

        # Extract tags
        tags = story.get("tags", [])
        category = tags[0] if tags else self.category

        return {
            "agency": "Lobsters",
            "category": category,
            "title": title,
            "url": url,
            "summary": story.get("description"),
            "content_text": story.get("description"),
            "published_at": self.parse_datetime(story.get("created_at")),
            "content_hash": self.content_hash(title),
            "platform_item_id": short_id,
            "author_id": story.get("submitter_user", {}).get("username", ""),
            "author_name": story.get("submitter_user", {}).get("username", ""),
            "author_handle": f"@{story.get('submitter_user', {}).get('username', '')}",
            "engagement_json": json.dumps(engagement),
        }
