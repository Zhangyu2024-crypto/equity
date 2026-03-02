"""Telegram Bot API notifier using httpx."""

from __future__ import annotations

import logging
from typing import Any

import httpx

from app.config import settings
from app.models import Digest, User

from .base import BaseNotifier, NotificationResult

logger = logging.getLogger(__name__)

_API_BASE = "https://api.telegram.org/bot{token}"


class TelegramNotifier(BaseNotifier):
    channel_type = "telegram"

    async def send(
        self,
        config: dict[str, Any],
        digest: Digest,
        user: User,
    ) -> NotificationResult:
        chat_id = str(config.get("chat_id", "")).strip()
        if not chat_id:
            return NotificationResult(
                success=False, channel_type=self.channel_type,
                error="No chat_id configured",
            )

        token = settings.telegram_bot_token
        if not token:
            return NotificationResult(
                success=False, channel_type=self.channel_type,
                error="Telegram bot token not configured on server",
            )

        # Build message (Telegram max 4096 chars)
        title = digest.title or "News Digest"
        body = (digest.content or "")[:3500]
        text = f"*{_escape_md(title)}*\n\n{body}"
        if len(text) > 4096:
            text = text[:4090] + "\n..."

        url = f"{_API_BASE.format(token=token)}/sendMessage"

        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(url, json={
                    "chat_id": chat_id,
                    "text": text,
                    "parse_mode": "Markdown",
                    "disable_web_page_preview": True,
                })
                data = resp.json()
                if not data.get("ok"):
                    error_desc = data.get("description", "Unknown Telegram error")
                    return NotificationResult(
                        success=False, channel_type=self.channel_type,
                        error=error_desc,
                    )

            logger.info("Telegram message sent to %s for digest %d", chat_id, digest.id)
            return NotificationResult(
                success=True, channel_type=self.channel_type,
                metadata={"chat_id": chat_id},
            )
        except Exception as exc:
            logger.exception("Telegram send failed for digest %d", digest.id)
            return NotificationResult(
                success=False, channel_type=self.channel_type,
                error=str(exc),
            )

    async def verify(self, config: dict[str, Any]) -> bool:
        chat_id = str(config.get("chat_id", "")).strip()
        if not chat_id or not settings.telegram_bot_token:
            return False
        try:
            url = f"{_API_BASE.format(token=settings.telegram_bot_token)}/getChat"
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.post(url, json={"chat_id": chat_id})
                return resp.json().get("ok", False)
        except Exception:
            return False


def _escape_md(text: str) -> str:
    """Escape Markdown V1 special characters."""
    for ch in ("_", "*", "[", "]", "(", ")", "~", "`", ">", "#", "+", "-", "=", "|", "{", "}", ".", "!"):
        text = text.replace(ch, f"\\{ch}")
    return text
