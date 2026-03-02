from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from apscheduler.events import EVENT_JOB_ERROR, EVENT_JOB_MISSED
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import settings
from app.models import Article
from app.sources.base import BaseSource
from app.sources.registry import build_sources

logger = logging.getLogger(__name__)


class Aggregator:
    """Orchestrates fetching from all sources and upserting into the database."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        sources: Optional[List[BaseSource]] = None,
    ) -> None:
        self.session_factory = session_factory
        self.sources: list[BaseSource] = list(sources) if sources is not None else build_sources()

    def source_names(self) -> list[str]:
        return [s.name for s in self.sources]

    def countries(self) -> list[str]:
        """Return sorted list of distinct country codes across all sources."""
        return sorted({s.country for s in self.sources})

    def sources_for_country(self, country: str) -> list[BaseSource]:
        code = BaseSource.normalize_country(country)
        return [s for s in self.sources if s.country == code]

    async def refresh_all(self) -> list[dict[str, Any]]:
        """Refresh every source concurrently; each source is isolated."""
        tasks = [self._safe_refresh(src) for src in self.sources]
        return await asyncio.gather(*tasks)

    async def refresh_country(self, country: str) -> list[dict[str, Any]]:
        """Refresh only sources belonging to a specific country."""
        targets = self.sources_for_country(country)
        if not targets:
            raise ValueError(f"No sources configured for country: {country}")
        tasks = [self._safe_refresh(src) for src in targets]
        return await asyncio.gather(*tasks)

    async def refresh_source(self, name: str) -> dict[str, Any]:
        src = self._find_source(name)
        if src is None:
            raise ValueError(f"Unknown source: {name}")
        return await self._safe_refresh(src)

    # ── Internal ─────────────────────────────────────────────────

    def _find_source(self, name: str) -> Optional[BaseSource]:
        for src in self.sources:
            if src.name == name:
                return src
        return None

    async def _safe_refresh(self, src: BaseSource) -> dict[str, Any]:
        try:
            items = src.inject_locale(await src.fetch())
            stored = await self._upsert(items)
            logger.info("Source %s: fetched=%d, stored=%d", src.name, len(items), stored)
            return {
                "source": src.name,
                "country": src.country,
                "fetched": len(items),
                "stored": stored,
                "error": None,
            }
        except Exception as exc:
            logger.exception("Source %s failed", src.name)
            return {
                "source": src.name,
                "country": src.country,
                "fetched": 0,
                "stored": 0,
                "error": str(exc),
            }

    async def _upsert(self, items: list[dict[str, Any]]) -> int:
        if not items:
            return 0

        now = datetime.now(timezone.utc)
        rows: dict[str, dict[str, Any]] = {}
        for item in items:
            url = item.get("url")
            title = item.get("title")
            agency = item.get("agency")
            if not url or not title or not agency:
                continue
            rows[url] = {
                "country": BaseSource.normalize_country(item.get("country")),
                "language": BaseSource.normalize_language(item.get("language")),
                "agency": str(agency),
                "category": str(item.get("category") or "general"),
                "title": str(title),
                "url": str(url),
                "summary": item.get("summary"),
                "published_at": item.get("published_at"),
                "fetched_at": now,
                "content_hash": item.get("content_hash"),
            }

        if not rows:
            return 0

        values = list(rows.values())
        async with self.session_factory() as session:
            stmt = sqlite_insert(Article).values(values)
            stmt = stmt.on_conflict_do_update(
                index_elements=["url"],
                set_={
                    "country": stmt.excluded.country,
                    "language": stmt.excluded.language,
                    "agency": stmt.excluded.agency,
                    "category": stmt.excluded.category,
                    "title": stmt.excluded.title,
                    "summary": stmt.excluded.summary,
                    "published_at": stmt.excluded.published_at,
                    "fetched_at": stmt.excluded.fetched_at,
                    "content_hash": stmt.excluded.content_hash,
                },
            )
            await session.execute(stmt)
            await session.commit()

        return len(values)


# ── Scheduler setup ──────────────────────────────────────────────


def create_scheduler(
    aggregator: Aggregator,
    ai_pipeline: Optional[Any] = None,
    notification_dispatcher: Optional[Any] = None,
) -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler(
        timezone=timezone.utc,
        job_defaults={
            "coalesce": True,
            "max_instances": 1,
            "misfire_grace_time": 300,
        },
    )
    scheduler.add_job(
        aggregator.refresh_all,
        trigger="interval",
        seconds=settings.poll_interval_seconds,
        id="refresh_all_sources",
        replace_existing=True,
        jitter=15,
    )

    # AI pipeline jobs — process new articles after each RSS cycle
    if ai_pipeline is not None:
        scheduler.add_job(
            ai_pipeline.process_new_articles,
            trigger="interval",
            seconds=settings.poll_interval_seconds + 60,
            id="ai_match_articles",
            replace_existing=True,
        )
        scheduler.add_job(
            ai_pipeline.generate_scheduled_digests,
            args=["hourly"],
            trigger="cron",
            hour="*",
            minute=5,
            id="ai_digest_hourly",
            replace_existing=True,
        )
        scheduler.add_job(
            ai_pipeline.generate_scheduled_digests,
            args=["daily"],
            trigger="cron",
            hour=8,
            minute=0,
            id="ai_digest_daily",
            replace_existing=True,
        )
        scheduler.add_job(
            ai_pipeline.generate_scheduled_digests,
            args=["weekly"],
            trigger="cron",
            day_of_week="mon",
            hour=8,
            minute=0,
            id="ai_digest_weekly",
            replace_existing=True,
        )

    # Notification jobs — dispatch new digests + retry failures
    if notification_dispatcher is not None:
        scheduler.add_job(
            notification_dispatcher.dispatch_new_digests,
            trigger="interval",
            seconds=300,
            id="notification_dispatch",
            replace_existing=True,
        )
        scheduler.add_job(
            notification_dispatcher.retry_failed,
            trigger="interval",
            seconds=600,
            id="notification_retry",
            replace_existing=True,
        )

    scheduler.add_listener(_on_job_event, EVENT_JOB_ERROR | EVENT_JOB_MISSED)
    return scheduler


def _on_job_event(event: Any) -> None:
    if event.code == EVENT_JOB_MISSED:
        logger.warning("Scheduler missed job: %s", event.job_id)
    elif event.code == EVENT_JOB_ERROR:
        logger.error("Scheduler job error: %s", event.job_id, exc_info=event.exception)
