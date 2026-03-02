"""Generic webhook notifier with optional HMAC signing."""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
from typing import Any

import httpx

from app.models import Digest, User

from .base import BaseNotifier, NotificationResult

logger = logging.getLogger(__name__)


class WebhookNotifier(BaseNotifier):
    channel_type = "webhook"

    async def send(
        self,
        config: dict[str, Any],
        digest: Digest,
        user: User,
    ) -> NotificationResult:
        url = str(config.get("url", "")).strip()
        if not url:
            return NotificationResult(
                success=False, channel_type=self.channel_type,
                error="No webhook URL configured",
            )

        payload = {
            "event": "digest.created",
            "digest_id": digest.id,
            "title": digest.title,
            "article_count": digest.article_count,
            "content": (digest.content or "")[:4000],
            "generated_at": (
                digest.generated_at.isoformat() if digest.generated_at else None
            ),
            "user": user.username,
        }

        body = json.dumps(payload, ensure_ascii=False)
        headers: dict[str, str] = {"Content-Type": "application/json"}

        # Optional HMAC-SHA256 signature
        secret = str(config.get("secret", "")).strip()
        if secret:
            sig = hmac.new(
                secret.encode(), body.encode(), hashlib.sha256,
            ).hexdigest()
            headers["X-Signature-256"] = f"sha256={sig}"

        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(url, content=body, headers=headers)
                resp.raise_for_status()

            logger.info("Webhook delivered to %s for digest %d", url, digest.id)
            return NotificationResult(
                success=True, channel_type=self.channel_type,
                metadata={"url": url, "status_code": resp.status_code},
            )
        except Exception as exc:
            logger.exception("Webhook delivery failed for digest %d", digest.id)
            return NotificationResult(
                success=False, channel_type=self.channel_type,
                error=str(exc),
            )

    async def verify(self, config: dict[str, Any]) -> bool:
        url = str(config.get("url", "")).strip()
        if not url:
            return False
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.head(url)
                return resp.status_code < 500
        except Exception:
            return False
