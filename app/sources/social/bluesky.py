from __future__ import annotations

import json
import logging
from typing import Any, Optional

import httpx

from app.sources.social._social_base import SocialSource

logger = logging.getLogger(__name__)


class BlueskySource(SocialSource):
    """Bluesky source via REST API search."""

    name = "bluesky_jetstream"
    platform = "bluesky"
    country = "xx"
    language = "en"
    category = "news"

    # Keywords to filter posts (case-insensitive)
    _KEYWORDS = [
        "breaking",
        "news",
        "alert",
        "urgent",
        "developing",
        "update",
        "report",
        "announced",
        "confirmed",
        "exclusive",
        "investigation",
        "crisis",
        "emergency",
    ]

    _POLLING_LIMIT = 50

    async def fetch(self) -> list[dict[str, Any]]:
        """Fetch posts from Bluesky via REST API."""
        cursor = await self._load_cursor()
        last_indexed_at = cursor.get("last_indexed_at")

        items: list[dict[str, Any]] = []

        # Search for each keyword
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            for keyword in self._KEYWORDS[:5]:  # Limit to 5 keywords to avoid rate limits
                try:
                    posts = await self._search_posts(
                        client, keyword, last_indexed_at, limit=self._POLLING_LIMIT,
                    )
                    items.extend(posts)
                except Exception as exc:
                    logger.warning(
                        "%s: keyword '%s' search failed: %s", self.name, keyword, exc,
                    )
                    continue

        # Update cursor to latest indexed_at
        if items:
            latest = max(
                (item.get("published_at") for item in items if item.get("published_at")),
                default=None,
            )
            if latest:
                await self._save_cursor({"last_indexed_at": latest.isoformat()})

        return self.inject_platform(items)

    async def _search_posts(
        self,
        client: httpx.AsyncClient,
        query: str,
        since: Optional[str],
        limit: int,
    ) -> list[dict[str, Any]]:
        """Search posts via app.bsky.feed.searchPosts."""
        params: dict[str, Any] = {
            "q": query,
            "limit": limit,
            "sort": "latest",
        }
        if since:
            params["since"] = since

        resp = await self._get(
            client,
            "https://public.api.bsky.app/xrpc/app.bsky.feed.searchPosts",
            params=params,
        )
        data = resp.json()
        posts = data.get("posts", [])

        items: list[dict[str, Any]] = []
        for post in posts:
            try:
                item = self._parse_post(post)
                if item:
                    items.append(item)
            except Exception as exc:
                logger.warning("%s: failed to parse post: %s", self.name, exc)
                continue

        return items

    def _parse_post(self, post: dict[str, Any]) -> Optional[dict[str, Any]]:
        """Parse a Bluesky post into Article format."""
        record = post.get("record", {})
        author = post.get("author", {})

        text = (record.get("text") or "").strip()
        if not text:
            return None

        # Extract AT URI and convert to web URL
        uri = post.get("uri", "")
        handle = author.get("handle", "")
        rkey = uri.split("/")[-1] if "/" in uri else ""
        web_url = f"https://bsky.app/profile/{handle}/post/{rkey}" if handle and rkey else uri

        title = text if len(text) <= 100 else f"{text[:97]}..."

        # Extract engagement metrics
        engagement = {
            "likes": post.get("likeCount", 0),
            "reposts": post.get("repostCount", 0),
            "replies": post.get("replyCount", 0),
        }

        # Extract media
        media = []
        embeds = record.get("embed", {})
        if embeds.get("$type") == "app.bsky.embed.images":
            for img in embeds.get("images", []):
                media.append({
                    "type": "image",
                    "alt": img.get("alt", ""),
                })

        return {
            "agency": f"Bluesky @{handle}",
            "category": self.category,
            "title": title,
            "url": web_url,
            "summary": text,
            "content_text": text,
            "published_at": self.parse_datetime(post.get("indexedAt")),
            "content_hash": self.content_hash(text),
            "platform_item_id": uri,
            "author_id": author.get("did", ""),
            "author_name": author.get("displayName", ""),
            "author_handle": f"@{handle}",
            "engagement_json": json.dumps(engagement),
            "media_json": json.dumps(media) if media else None,
            "parent_item_id": record.get("reply", {}).get("parent", {}).get("uri"),
        }
