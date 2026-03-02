"""Notification dispatcher — routes digests to the correct channel and
handles batch delivery + failure retry.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models import (
    Digest,
    NotificationChannel,
    NotificationLog,
    Subscription,
    User,
)

from .base import BaseNotifier, NotificationResult
from .email import EmailNotifier
from .telegram import TelegramNotifier
from .webhook import WebhookNotifier
from .wechat import WeChatNotifier

logger = logging.getLogger(__name__)

# Registry of available notifiers
_NOTIFIERS: dict[str, BaseNotifier] = {
    "email": EmailNotifier(),
    "webhook": WebhookNotifier(),
    "telegram": TelegramNotifier(),
    "wechat": WeChatNotifier(),
}


def get_notifier(channel_type: str) -> Optional[BaseNotifier]:
    return _NOTIFIERS.get(channel_type)


def register_notifier(notifier: BaseNotifier) -> None:
    _NOTIFIERS[notifier.channel_type] = notifier


class NotificationDispatcher:
    """Sends digest notifications through all active channels for a user."""

    MAX_RETRIES = 3

    def __init__(
        self, session_factory: async_sessionmaker[AsyncSession],
    ) -> None:
        self.session_factory = session_factory

    async def dispatch_digest(self, digest_id: int) -> list[dict[str, Any]]:
        """Send a digest through all of the owning user's active channels."""
        results: list[dict[str, Any]] = []

        async with self.session_factory() as session:
            digest = await session.get(Digest, digest_id)
            if not digest:
                logger.warning("Digest %d not found for dispatch", digest_id)
                return results

            user = await session.get(User, digest.user_id)
            if not user:
                return results

            channels = (
                await session.scalars(
                    select(NotificationChannel).where(
                        NotificationChannel.user_id == user.id,
                        NotificationChannel.is_active.is_(True),
                    )
                )
            ).all()

            for ch in channels:
                notifier = get_notifier(ch.channel_type)
                if notifier is None:
                    logger.warning("No notifier for channel type %s", ch.channel_type)
                    continue

                config = _parse_config(ch.config)

                log = NotificationLog(
                    user_id=user.id,
                    digest_id=digest.id,
                    channel_id=ch.id,
                    status="pending",
                )
                session.add(log)
                await session.flush()

                result = await notifier.send(config, digest, user)

                log.status = "sent" if result.success else "failed"
                log.error_message = result.error
                log.sent_at = datetime.now(timezone.utc) if result.success else None
                await session.commit()

                results.append({
                    "channel_id": ch.id,
                    "channel_type": ch.channel_type,
                    "success": result.success,
                    "error": result.error,
                })

        return results

    async def dispatch_new_digests(self) -> dict[str, Any]:
        """Find digests that have not been dispatched yet and send them."""
        async with self.session_factory() as session:
            # Digests without any notification log entry
            already_dispatched = select(NotificationLog.digest_id).distinct()
            digests = (
                await session.scalars(
                    select(Digest)
                    .where(Digest.id.notin_(already_dispatched))
                    .order_by(Digest.generated_at)
                    .limit(50)
                )
            ).all()

        sent = 0
        errors = 0
        for d in digests:
            try:
                results = await self.dispatch_digest(d.id)
                if any(r["success"] for r in results):
                    sent += 1
                elif results:
                    errors += 1
            except Exception:
                logger.exception("Dispatch failed for digest %d", d.id)
                errors += 1

        return {"dispatched": sent, "errors": errors, "total": len(digests)}

    async def retry_failed(self) -> dict[str, Any]:
        """Retry failed notification logs that haven't exceeded MAX_RETRIES."""
        async with self.session_factory() as session:
            logs = (
                await session.scalars(
                    select(NotificationLog).where(
                        NotificationLog.status == "failed",
                        NotificationLog.retry_count < self.MAX_RETRIES,
                    ).limit(50)
                )
            ).all()

        retried = 0
        succeeded = 0
        for log_entry in logs:
            async with self.session_factory() as session:
                # Re-fetch to ensure fresh state
                log = await session.get(NotificationLog, log_entry.id)
                if not log or log.status != "failed":
                    continue

                digest = await session.get(Digest, log.digest_id) if log.digest_id else None
                if not digest:
                    continue

                user = await session.get(User, log.user_id)
                channel = await session.get(NotificationChannel, log.channel_id) if log.channel_id else None
                if not user or not channel:
                    continue

                notifier = get_notifier(channel.channel_type)
                if not notifier:
                    continue

                config = _parse_config(channel.config)
                result = await notifier.send(config, digest, user)

                log.retry_count += 1
                if result.success:
                    log.status = "sent"
                    log.sent_at = datetime.now(timezone.utc)
                    log.error_message = None
                    succeeded += 1
                else:
                    log.error_message = result.error

                await session.commit()
                retried += 1

        logger.info(
            "Notification retry: %d retried, %d succeeded", retried, succeeded,
        )
        return {"retried": retried, "succeeded": succeeded}


def _parse_config(raw: Optional[str]) -> dict[str, Any]:
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        return {}
