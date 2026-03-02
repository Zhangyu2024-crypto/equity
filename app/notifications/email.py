"""Email notifier using aiosmtplib."""

from __future__ import annotations

import logging
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path
from typing import Any

from app.config import settings
from app.models import Digest, User

from .base import BaseNotifier, NotificationResult

logger = logging.getLogger(__name__)

_TEMPLATE_DIR = Path(__file__).resolve().parent / "templates"


def _load_email_template() -> str:
    path = _TEMPLATE_DIR / "digest_email.html"
    if path.exists():
        return path.read_text(encoding="utf-8")
    # Minimal fallback
    return (
        "<html><body>"
        "<h1>{title}</h1>"
        "<div>{content}</div>"
        "<p><small>Generated at {generated_at}</small></p>"
        "</body></html>"
    )


class EmailNotifier(BaseNotifier):
    channel_type = "email"

    async def send(
        self,
        config: dict[str, Any],
        digest: Digest,
        user: User,
    ) -> NotificationResult:
        recipient = str(config.get("email") or user.email).strip()
        if not recipient:
            return NotificationResult(
                success=False, channel_type=self.channel_type,
                error="No recipient email configured",
            )

        if not settings.smtp_host:
            return NotificationResult(
                success=False, channel_type=self.channel_type,
                error="SMTP not configured on server",
            )

        try:
            import aiosmtplib  # type: ignore[import-untyped]
        except ImportError:
            return NotificationResult(
                success=False, channel_type=self.channel_type,
                error="aiosmtplib not installed",
            )

        subject = f"[News Digest] {digest.title or 'Your Digest'}"
        html_template = _load_email_template()
        html_body = html_template.format(
            title=digest.title or "News Digest",
            content=digest.content or "",
            generated_at=(
                digest.generated_at.strftime("%Y-%m-%d %H:%M UTC")
                if digest.generated_at else ""
            ),
            article_count=digest.article_count,
            username=user.username,
        )

        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = (
            f"{settings.smtp_from_name} <{settings.smtp_from_email}>"
            if settings.smtp_from_name
            else settings.smtp_from_email
        )
        msg["To"] = recipient

        # Plain-text fallback
        plain = (digest.content or digest.title or "No content")[:2000]
        msg.attach(MIMEText(plain, "plain", "utf-8"))
        msg.attach(MIMEText(html_body, "html", "utf-8"))

        try:
            await aiosmtplib.send(
                msg,
                hostname=settings.smtp_host,
                port=settings.smtp_port,
                username=settings.smtp_user or None,
                password=settings.smtp_password or None,
                use_tls=settings.smtp_use_tls,
                start_tls=not settings.smtp_use_tls,
            )
            logger.info("Email sent to %s for digest %d", recipient, digest.id)
            return NotificationResult(
                success=True, channel_type=self.channel_type,
                metadata={"recipient": recipient},
            )
        except Exception as exc:
            logger.exception("Email send failed for digest %d", digest.id)
            return NotificationResult(
                success=False, channel_type=self.channel_type,
                error=str(exc),
            )

    async def verify(self, config: dict[str, Any]) -> bool:
        email = str(config.get("email", "")).strip()
        return bool(email and "@" in email and settings.smtp_host)
