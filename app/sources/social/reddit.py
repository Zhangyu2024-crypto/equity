from __future__ import annotations

import logging
import time
from datetime import datetime, timezone
from typing import Any, Optional

import httpx

from app.config import settings
from app.sources.social._social_base import SocialSource

logger = logging.getLogger(__name__)


class RedditSource(SocialSource):
    """Reddit subreddit source via JSON API with optional OAuth."""

    name = "reddit_worldnews"
    platform = "reddit"
    country = "xx"
    language = "en"
    category = "news"

    # (subreddit_name, category)
    subreddits: list[tuple[str, str]] = [
        ("worldnews", "world"),
        ("news", "general"),
        ("geopolitics", "politics"),
        ("technology", "technology"),
        ("economics", "business"),
        ("science", "science"),
    ]

    def __init__(self) -> None:
        super().__init__()
        self._client_id = (settings.reddit_client_id or "").strip()
        self._client_secret = (settings.reddit_client_secret or "").strip()
        self._oauth_token: Optional[str] = None
        self._token_expires_at: float = 0.0
        self._ua = f"{settings.user_agent} reddit-source/1.0"

    async def fetch(self) -> list[dict[str, Any]]:
        cursor = await self._load_cursor()
        next_cursor: dict[str, Any] = dict(cursor)
        items: list[dict[str, Any]] = []

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            token = await self._ensure_token(client)

            for subreddit, category in self.subreddits:
                try:
                    new_items, newest = await self._fetch_subreddit(
                        client, subreddit, category,
                        last_seen=str(cursor.get(subreddit) or ""),
                        token=token,
                    )
                except Exception as exc:
                    logger.warning(
                        "%s: r/%s failed: %s", self.name, subreddit, exc,
                    )
                    continue

                items.extend(new_items)
                if newest:
                    next_cursor[subreddit] = newest

        if next_cursor != cursor:
            await self._save_cursor(next_cursor)

        return self.inject_platform(items)

    # ── Subreddit fetching ───────────────────────────────────────

    async def _fetch_subreddit(
        self,
        client: httpx.AsyncClient,
        subreddit: str,
        category: str,
        last_seen: str,
        token: Optional[str],
    ) -> tuple[list[dict[str, Any]], str]:
        url = f"https://www.reddit.com/r/{subreddit}/new.json"
        params: dict[str, Any] = {"limit": 25}

        try:
            resp = await self._get(
                client, url, params=params, headers=self._headers_for(token),
            )
        except httpx.HTTPStatusError as exc:
            # Retry without token on auth failure.
            if token and exc.response.status_code in {401, 403}:
                logger.warning(
                    "%s: token rejected for r/%s, retrying unauthenticated",
                    self.name, subreddit,
                )
                resp = await self._get(
                    client, url, params=params, headers=self._headers_for(None),
                )
            else:
                raise

        data = resp.json()
        children = (data.get("data") or {}).get("children") or []

        items: list[dict[str, Any]] = []
        newest_fullname = ""

        for idx, child in enumerate(children):
            post = child.get("data") or {}
            fullname = str(post.get("name") or "")

            if idx == 0 and fullname:
                newest_fullname = fullname

            # Stop at previously seen post.
            if last_seen and fullname == last_seen:
                break

            title = (post.get("title") or "").strip()
            permalink = (post.get("permalink") or "").strip()
            if not title or not permalink:
                continue

            selftext = (post.get("selftext") or "").strip() or None

            created_utc = post.get("created_utc")
            published_at = None
            if isinstance(created_utc, (int, float)):
                published_at = datetime.fromtimestamp(
                    float(created_utc), tz=timezone.utc,
                )

            article_url = (
                permalink if permalink.startswith("http")
                else f"https://www.reddit.com{permalink}"
            )

            items.append({
                "agency": f"Reddit r/{subreddit}",
                "category": category or self.category,
                "title": title,
                "url": article_url,
                "summary": selftext,
                "published_at": published_at,
                "content_hash": self.content_hash(f"{title}|{selftext or ''}"),
            })

        return items, newest_fullname or last_seen

    # ── OAuth token management ───────────────────────────────────

    async def _ensure_token(self, client: httpx.AsyncClient) -> Optional[str]:
        """Return a cached OAuth token or fetch a new one. ``None`` if no creds."""
        if not self._client_id or not self._client_secret:
            return None

        now = time.monotonic()
        if self._oauth_token and now < self._token_expires_at:
            return self._oauth_token

        try:
            resp = await self._post(
                client,
                "https://www.reddit.com/api/v1/access_token",
                data={"grant_type": "client_credentials"},
                auth=(self._client_id, self._client_secret),
                headers={
                    "User-Agent": self._ua,
                    "Content-Type": "application/x-www-form-urlencoded",
                },
            )
            body = resp.json()
        except Exception as exc:
            logger.warning("%s: OAuth token request failed: %s", self.name, exc)
            return None

        token = (body.get("access_token") or "").strip()
        if not token:
            logger.warning("%s: empty OAuth token in response", self.name)
            return None

        self._oauth_token = token
        self._token_expires_at = now + 3600
        return token

    # ── Header helpers ───────────────────────────────────────────

    def _headers_for(self, token: Optional[str]) -> dict[str, str]:
        headers = {"User-Agent": self._ua, "Accept": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return headers
