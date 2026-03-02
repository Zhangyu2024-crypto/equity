from __future__ import annotations

import logging
from typing import Any

import httpx
from bs4 import BeautifulSoup

from app.sources.social._social_base import SocialSource

logger = logging.getLogger(__name__)


class TelegramSource(SocialSource):
    """Public Telegram channel source via web-preview HTML scraping."""

    name = "telegram_channels"
    platform = "telegram"
    country = "xx"
    language = "en"
    category = "news"

    # (channel_username, category)
    channels: list[tuple[str, str]] = [
        ("bbcworld", "world"),
        ("aljazeeraenglish", "world"),
        ("Reuters", "world"),
        ("cnnbrk", "breaking"),
        ("dwnews", "world"),
        ("FinancialTimes", "business"),
    ]

    async def fetch(self) -> list[dict[str, Any]]:
        cursor = await self._load_cursor()
        next_cursor: dict[str, Any] = dict(cursor)
        items: list[dict[str, Any]] = []

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            for username, category in self.channels:
                try:
                    new_items, max_id = await self._fetch_channel(
                        client, username, category,
                        last_seen_id=_to_int(cursor.get(username)),
                    )
                except Exception as exc:
                    logger.warning(
                        "%s: channel @%s failed: %s", self.name, username, exc,
                    )
                    continue

                items.extend(new_items)
                if max_id > _to_int(next_cursor.get(username)):
                    next_cursor[username] = max_id

        if next_cursor != cursor:
            await self._save_cursor(next_cursor)

        return self.inject_platform(items)

    async def _fetch_channel(
        self,
        client: httpx.AsyncClient,
        username: str,
        category: str,
        last_seen_id: int,
    ) -> tuple[list[dict[str, Any]], int]:
        resp = await self._get(client, f"https://t.me/s/{username}")
        soup = BeautifulSoup(resp.text, "html.parser")

        items: list[dict[str, Any]] = []
        max_id = last_seen_id

        for node in soup.select(".tgme_widget_message"):
            post_ref = (node.get("data-post") or "").strip()
            if "/" not in post_ref:
                continue

            _, msg_id_raw = post_ref.rsplit("/", 1)
            msg_id = _to_int(msg_id_raw)
            if msg_id <= 0:
                continue

            if msg_id > max_id:
                max_id = msg_id
            if msg_id <= last_seen_id:
                continue

            # Extract message text from body or caption.
            text_node = (
                node.select_one(".tgme_widget_message_text")
                or node.select_one(".tgme_widget_message_caption")
            )
            text = text_node.get_text(" ", strip=True) if text_node else ""
            if not text:
                continue

            title = text if len(text) <= 180 else f"{text[:177].rstrip()}..."

            time_tag = node.select_one("time")
            published = self.parse_datetime(
                time_tag.get("datetime") if time_tag is not None else None
            )

            items.append({
                "agency": f"Telegram @{username}",
                "category": category or self.category,
                "title": title,
                "url": f"https://t.me/{post_ref}",
                "summary": text,
                "published_at": published,
                "content_hash": self.content_hash(f"{title}|{text}"),
            })

        return items, max_id


def _to_int(value: Any) -> int:
    """Safely convert a value to int, returning 0 on failure."""
    try:
        return int(str(value))
    except (TypeError, ValueError):
        return 0
