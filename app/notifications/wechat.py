"""WeChat Official Account template message notifier."""

from __future__ import annotations

import logging
from typing import Any

import httpx

from app.models import Digest, User

from .base import BaseNotifier, NotificationResult

logger = logging.getLogger(__name__)

_TOKEN_URL = "https://api.weixin.qq.com/cgi-bin/token"
_SEND_URL = "https://api.weixin.qq.com/cgi-bin/message/template/send"


class WeChatNotifier(BaseNotifier):
    channel_type = "wechat"

    async def send(
        self,
        config: dict[str, Any],
        digest: Digest,
        user: User,
    ) -> NotificationResult:
        app_id = str(config.get("app_id", "")).strip()
        app_secret = str(config.get("app_secret", "")).strip()
        openid = str(config.get("openid", "")).strip()
        template_id = str(config.get("template_id", "")).strip()

        if not all([app_id, app_secret, openid, template_id]):
            return NotificationResult(
                success=False, channel_type=self.channel_type,
                error="Missing WeChat config: app_id, app_secret, openid, template_id required",
            )

        try:
            access_token = await self._get_access_token(app_id, app_secret)
        except Exception as exc:
            return NotificationResult(
                success=False, channel_type=self.channel_type,
                error=f"Failed to get access token: {exc}",
            )

        title = (digest.title or "News Digest")[:20]
        content = (digest.content or "")[:200]
        generated = (
            digest.generated_at.strftime("%Y-%m-%d %H:%M")
            if digest.generated_at else ""
        )

        payload = {
            "touser": openid,
            "template_id": template_id,
            "data": {
                "first": {"value": title, "color": "#173177"},
                "keyword1": {"value": f"{digest.article_count} articles"},
                "keyword2": {"value": generated},
                "remark": {"value": content},
            },
        }

        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    f"{_SEND_URL}?access_token={access_token}",
                    json=payload,
                )
                data = resp.json()
                if data.get("errcode", 0) != 0:
                    return NotificationResult(
                        success=False, channel_type=self.channel_type,
                        error=data.get("errmsg", "Unknown WeChat error"),
                    )

            logger.info("WeChat message sent to %s for digest %d", openid, digest.id)
            return NotificationResult(
                success=True, channel_type=self.channel_type,
                metadata={"openid": openid},
            )
        except Exception as exc:
            logger.exception("WeChat send failed for digest %d", digest.id)
            return NotificationResult(
                success=False, channel_type=self.channel_type,
                error=str(exc),
            )

    async def verify(self, config: dict[str, Any]) -> bool:
        app_id = str(config.get("app_id", "")).strip()
        app_secret = str(config.get("app_secret", "")).strip()
        if not app_id or not app_secret:
            return False
        try:
            await self._get_access_token(app_id, app_secret)
            return True
        except Exception:
            return False

    async def _get_access_token(self, app_id: str, app_secret: str) -> str:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(_TOKEN_URL, params={
                "grant_type": "client_credential",
                "appid": app_id,
                "secret": app_secret,
            })
            data = resp.json()
            token = data.get("access_token")
            if not token:
                raise ValueError(data.get("errmsg", "No access_token in response"))
            return str(token)
