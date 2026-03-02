from __future__ import annotations

import json
import logging
from typing import Any

import httpx

from app.sources.social._social_base import SocialSource

logger = logging.getLogger(__name__)


class MastodonSource(SocialSource):
    """Mastodon source via REST API (public timeline polling)."""

    name = "mastodon_news"
    platform = "mastodon"
    country = "xx"
    language = "en"
    category = "news"

    # Instances to monitor (news-focused)
    _INSTANCES = [
        ("mastodon.social", "general"),
        ("journa.host", "journalism"),
        ("newsie.social", "news"),
        ("infosec.exchange", "security"),
        ("fosstodon.org", "opensource"),
        ("techhub.social", "technology"),
    ]

    _LIMIT_PER_INSTANCE = 40

    async def fetch(self) -> list[dict[str, Any]]:
        cursor = await self._load_cursor()
        next_cursor: dict[str, Any] = dict(cursor)
        items: list[dict[str, Any]] = []

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            for instance, category in self._INSTANCES:
                try:
                    new_items, max_id = await self._fetch_instance(
                        client,
                        instance,
                        category,
                        since_id=cursor.get(instance),
                    )
                except Exception as exc:
                    logger.warning(
                        "%s: instance %s failed: %s", self.name, instance, exc,
                    )
                    continue

                items.extend(new_items)
                if max_id:
                    next_cursor[instance] = max_id

        if next_cursor != cursor:
            await self._save_cursor(next_cursor)

        return self.inject_platform(items)

    async def _fetch_instance(
        self,
        client: httpx.AsyncClient,
        instance: str,
        category: str,
        since_id: str | None,
    ) -> tuple[list[dict[str, Any]], str]:
        """Fetch public timeline from a Mastodon instance."""
        url = f"https://{instance}/api/v1/timelines/public"
        params: dict[str, Any] = {
            "limit": self._LIMIT_PER_INSTANCE,
            "local": False,  # Include federated posts
        }
        if since_id:
            params["since_id"] = since_id

        resp = await self._get(
            client,
            url,
            params=params,
            headers={"Accept": "application/json"},
        )
        statuses = resp.json()

        items: list[dict[str, Any]] = []
        max_id = since_id or ""

        for status in statuses:
            try:
                item = self._parse_status(status, instance, category)
                if item:
                    items.append(item)
                    status_id = str(status.get("id", ""))
                    if status_id > max_id:
                        max_id = status_id
            except Exception as exc:
                logger.warning("%s: failed to parse status: %s", self.name, exc)
                continue

        return items, max_id

    def _parse_status(
        self, status: dict[str, Any], instance: str, category: str,
    ) -> dict[str, Any] | None:
        """Parse a Mastodon status into Article format."""
        account = status.get("account", {})
        content = (status.get("content") or "").strip()

        if not content:
            return None

        # Strip HTML tags from content
        text = self.clean_html(content)
        if not text:
            return None

        # Filter: only include posts with news-related keywords
        text_lower = text.lower()
        keywords = ["news", "breaking", "report", "update", "announced", "alert"]
        if not any(kw in text_lower for kw in keywords):
            return None

        status_id = str(status.get("id", ""))
        url = status.get("url") or status.get("uri", "")
        title = text if len(text) <= 100 else f"{text[:97]}..."

        # Extract engagement
        engagement = {
            "favourites": status.get("favourites_count", 0),
            "reblogs": status.get("reblogs_count", 0),
            "replies": status.get("replies_count", 0),
        }

        # Extract media
        media = []
        for attachment in status.get("media_attachments", []):
            media.append({
                "type": attachment.get("type", "unknown"),
                "url": attachment.get("url", ""),
                "preview": attachment.get("preview_url", ""),
                "description": attachment.get("description", ""),
            })

        acct = account.get("acct", "")
        # If acct doesn't contain @, it's local to this instance
        if "@" not in acct:
            acct = f"{acct}@{instance}"

        return {
            "agency": f"Mastodon @{acct}",
            "category": category or self.category,
            "title": title,
            "url": url,
            "summary": text,
            "content_text": text,
            "published_at": self.parse_datetime(status.get("created_at")),
            "content_hash": self.content_hash(text),
            "platform_item_id": f"{instance}:{status_id}",
            "author_id": account.get("id", ""),
            "author_name": account.get("display_name", ""),
            "author_handle": f"@{acct}",
            "engagement_json": json.dumps(engagement),
            "media_json": json.dumps(media) if media else None,
            "parent_item_id": status.get("in_reply_to_id"),
            "is_deleted": False,
        }
