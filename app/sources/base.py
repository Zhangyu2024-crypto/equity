from __future__ import annotations

import asyncio
import hashlib
import html
import re
import time
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

import httpx
from dateutil import parser as dateutil_parser

from app.config import settings


class HostRateLimiter:
    """Enforce a minimum interval between requests to the same host."""

    def __init__(self, min_interval: float) -> None:
        self._min_interval = min_interval
        self._lock = asyncio.Lock()
        self._next_allowed: dict[str, float] = {}

    async def wait(self, host: str) -> None:
        async with self._lock:
            now = time.monotonic()
            ready = self._next_allowed.get(host, now)
            delay = max(0.0, ready - now)
            self._next_allowed[host] = max(ready, now) + self._min_interval
        if delay > 0:
            await asyncio.sleep(delay)


_rate_limiter = HostRateLimiter(
    min_interval=1.0 / max(settings.rate_limit_per_host, 0.01),
)


class BaseSource(ABC):
    """Abstract base for all news source adapters."""

    name: str = "base"
    category: str = "general"
    country: str = "us"
    language: str = "en"

    def __init__(self) -> None:
        self._timeout = httpx.Timeout(
            settings.request_timeout,
            connect=settings.connect_timeout,
        )
        self._headers = {
            "User-Agent": settings.user_agent,
            "Accept": "text/html, application/xml, application/rss+xml, */*;q=0.8",
        }
        # Canonicalize locale metadata once per instance.
        self.country = self.normalize_country(self.country)
        self.language = self.normalize_language(self.language)

    # ── HTTP helpers ─────────────────────────────────────────────

    async def _get(
        self,
        client: httpx.AsyncClient,
        url: str,
        **kwargs: Any,
    ) -> httpx.Response:
        host = urlparse(url).netloc.lower()
        await _rate_limiter.wait(host)

        headers = {**self._headers, **(kwargs.pop("headers", None) or {})}
        resp = await client.get(
            url,
            headers=headers,
            follow_redirects=True,
            **kwargs,
        )
        resp.raise_for_status()
        return resp

    async def _post(
        self,
        client: httpx.AsyncClient,
        url: str,
        **kwargs: Any,
    ) -> httpx.Response:
        host = urlparse(url).netloc.lower()
        await _rate_limiter.wait(host)

        headers = {**self._headers, **(kwargs.pop("headers", None) or {})}
        resp = await client.post(
            url,
            headers=headers,
            follow_redirects=True,
            **kwargs,
        )
        resp.raise_for_status()
        return resp

    # ── Parsing helpers ──────────────────────────────────────────

    @staticmethod
    def parse_datetime(value: Optional[str]) -> Optional[datetime]:
        if not value:
            return None
        try:
            dt = dateutil_parser.parse(value)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc)
        except Exception:
            return None

    @staticmethod
    def content_hash(text: str) -> str:
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    @staticmethod
    def clean_html(text: Optional[str]) -> Optional[str]:
        """Strip HTML tags and unescape entities from RSS summary text."""
        if not text:
            return None
        cleaned = re.sub(r"<[^>]+>", " ", text)
        cleaned = html.unescape(cleaned)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        return cleaned or None

    @staticmethod
    def normalize_country(value: Optional[str]) -> str:
        """Normalize a country code to lowercase (e.g. 'US' -> 'us')."""
        return (str(value or "").strip().lower()) or "us"

    @staticmethod
    def normalize_language(value: Optional[str]) -> str:
        """Normalize a language code to lowercase with hyphens."""
        return (str(value or "").strip().replace("_", "-").lower()) or "en"

    def inject_locale(self, items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Inject normalized country and language into every fetched article dict."""
        for item in items:
            item["country"] = self.normalize_country(item.get("country") or self.country)
            item["language"] = self.normalize_language(item.get("language") or self.language)
        return items

    # ── Interface ────────────────────────────────────────────────

    @abstractmethod
    async def fetch(self) -> List[Dict[str, Any]]:
        """Return a list of article dicts ready for upsert."""
        ...
