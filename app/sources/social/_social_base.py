from __future__ import annotations

import json
import logging
from abc import abstractmethod
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models import SourceState
from app.sources.base import BaseSource
from app.sources.news._tiering import resolve_tier

logger = logging.getLogger(__name__)


class SocialSource(BaseSource):
    """Abstract base for social-media source adapters with cursor persistence."""

    platform: str = ""
    tier: int = 3

    def __init__(self) -> None:
        super().__init__()
        self.tier = resolve_tier(self.name)
        self._session_factory: Optional[async_sessionmaker[AsyncSession]] = None

    # ── Session factory injection ────────────────────────────────

    def set_session_factory(
        self, factory: async_sessionmaker[AsyncSession],
    ) -> None:
        self._session_factory = factory

    # ── Cursor persistence ───────────────────────────────────────

    async def _load_cursor(self) -> dict[str, Any]:
        """Load JSON cursor from the ``source_state`` table."""
        if self._session_factory is None:
            logger.warning("%s: no session_factory; cursor load skipped", self.name)
            return {}
        try:
            async with self._session_factory() as session:
                row = await session.get(SourceState, self.name)
        except Exception:
            logger.warning("%s: cursor load failed", self.name, exc_info=True)
            return {}
        if row is None or not row.cursor_data:
            return {}
        try:
            parsed = json.loads(row.cursor_data)
            return parsed if isinstance(parsed, dict) else {}
        except (json.JSONDecodeError, TypeError):
            logger.warning("%s: corrupt cursor JSON, resetting", self.name)
            return {}

    async def _save_cursor(self, data: dict[str, Any]) -> None:
        """Upsert JSON cursor into the ``source_state`` table."""
        if self._session_factory is None:
            logger.warning("%s: no session_factory; cursor save skipped", self.name)
            return
        payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        now = datetime.now(timezone.utc)
        try:
            async with self._session_factory() as session:
                stmt = sqlite_insert(SourceState).values(
                    source_name=self.name,
                    cursor_data=payload,
                    updated_at=now,
                )
                stmt = stmt.on_conflict_do_update(
                    index_elements=["source_name"],
                    set_={
                        "cursor_data": stmt.excluded.cursor_data,
                        "updated_at": stmt.excluded.updated_at,
                    },
                )
                await session.execute(stmt)
                await session.commit()
        except Exception:
            logger.warning("%s: cursor save failed", self.name, exc_info=True)

    # ── Platform injection helper ────────────────────────────────

    def inject_platform(self, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Set ``platform`` on every article dict."""
        value = self.platform or self.name
        for item in items:
            item.setdefault("platform", value)
        return items

    # ── Interface ────────────────────────────────────────────────

    @abstractmethod
    async def fetch(self) -> list[dict[str, Any]]:
        ...
