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
from app.sources.news._tiering import DEFAULT_TIER_INTERVALS, VALID_TIERS
from app.sources.registry import build_custom_sources, build_sources

logger = logging.getLogger(__name__)


def _poll_seconds(tier: int) -> int:
    """Return polling interval for a tier, with env-var override support."""
    env_key = f"poll_interval_tier{tier}_seconds"
    raw = getattr(settings, env_key, None)
    try:
        val = int(raw)  # type: ignore[arg-type]
        if val > 0:
            return val
    except (TypeError, ValueError):
        pass
    return DEFAULT_TIER_INTERVALS[tier]


class Aggregator:
    """Orchestrates fetching from all sources and upserting into the database."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        sources: Optional[List[BaseSource]] = None,
    ) -> None:
        self.session_factory = session_factory
        self.sources: list[BaseSource] = list(sources) if sources is not None else build_sources()
        self._inject_session_factories(self.sources)

    def _inject_session_factories(self, sources: list[BaseSource]) -> None:
        for src in sources:
            inject = getattr(src, "set_session_factory", None)
            if callable(inject):
                inject(self.session_factory)

    async def reload_sources(self) -> list[BaseSource]:
        """Rebuild source list from code-discovered + DB custom sources."""
        built_in = build_sources()
        async with self.session_factory() as session:
            custom = await build_custom_sources(
                session,
                existing_names={s.name for s in built_in},
            )
        merged = built_in + custom
        self._inject_session_factories(merged)
        self.sources = merged
        logger.info(
            "Source registry reloaded: builtin=%d custom=%d total=%d",
            len(built_in), len(custom), len(merged),
        )
        return merged

    def source_names(self) -> list[str]:
        return [s.name for s in self.sources]

    def countries(self) -> list[str]:
        """Return sorted list of distinct country codes across all sources."""
        return sorted({s.country for s in self.sources})

    def sources_for_country(self, country: str) -> list[BaseSource]:
        code = BaseSource.normalize_country(country)
        return [s for s in self.sources if s.country == code]

    def sources_for_tier(self, tier: int) -> list[BaseSource]:
        """Return sources belonging to a given tier (1, 2, or 3)."""
        return [s for s in self.sources if getattr(s, "tier", 3) == tier]

    async def refresh_tier(self, tier: int) -> list[dict[str, Any]]:
        """Refresh only sources in the specified tier."""
        targets = self.sources_for_tier(tier)
        if not targets:
            logger.debug("No sources for tier %d", tier)
            return []
        logger.info("Refreshing tier %d (%d sources)", tier, len(targets))
        tasks = [self._safe_refresh(src) for src in targets]
        return await asyncio.gather(*tasks)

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
                "platform": item.get("platform") or "rss",
                "platform_item_id": item.get("platform_item_id"),
                "content_text": item.get("content_text"),
                "author_id": item.get("author_id"),
                "author_name": item.get("author_name"),
                "author_handle": item.get("author_handle"),
                "engagement_json": item.get("engagement_json"),
                "media_json": item.get("media_json"),
                "parent_item_id": item.get("parent_item_id"),
                "is_deleted": item.get("is_deleted", False),
                "is_edited": item.get("is_edited", False),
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
                    "platform": stmt.excluded.platform,
                    "platform_item_id": stmt.excluded.platform_item_id,
                    "content_text": stmt.excluded.content_text,
                    "author_id": stmt.excluded.author_id,
                    "author_name": stmt.excluded.author_name,
                    "author_handle": stmt.excluded.author_handle,
                    "engagement_json": stmt.excluded.engagement_json,
                    "media_json": stmt.excluded.media_json,
                    "parent_item_id": stmt.excluded.parent_item_id,
                    "is_deleted": stmt.excluded.is_deleted,
                    "is_edited": stmt.excluded.is_edited,
                },
            )
            await session.execute(stmt)
            await session.commit()

        return len(values)


# ── Scheduler setup ──────────────────────────────────────────────


def create_scheduler(
    aggregator: Aggregator,
    ai_pipeline: Optional[Any] = None,
    smart_pipeline: Optional[Any] = None,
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
    # Tier-based polling: tier 1 (5min), tier 2 (25min), tier 3 (60min)
    for tier in VALID_TIERS:
        interval = _poll_seconds(tier)
        scheduler.add_job(
            aggregator.refresh_tier,
            args=[tier],
            trigger="interval",
            seconds=interval,
            id=f"refresh_tier{tier}_sources",
            replace_existing=True,
            jitter=15 if tier == 1 else 30,
        )
        logger.info("Tier %d: %d sources, polling every %ds",
                     tier, len(aggregator.sources_for_tier(tier)), interval)

    # AI pipeline jobs — process new articles after each RSS cycle
    if ai_pipeline is not None:
        scheduler.add_job(
            ai_pipeline.process_new_articles,
            trigger="interval",
            seconds=_poll_seconds(1) + 60,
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

    # Smart pipeline jobs
    if smart_pipeline is not None:
        scheduler.add_job(
            smart_pipeline.process_smart_subscriptions,
            trigger="interval",
            seconds=_poll_seconds(1) + 90,
            id="smart_match_articles",
            replace_existing=True,
        )
        scheduler.add_job(
            smart_pipeline.run_scheduled_analyses,
            args=["hourly"],
            trigger="cron",
            hour="*",
            minute=0,
            id="smart_analysis_hourly",
            replace_existing=True,
        )
        scheduler.add_job(
            smart_pipeline.generate_scheduled_smart_digests,
            args=["hourly"],
            trigger="cron",
            hour="*",
            minute=10,
            id="smart_digest_hourly",
            replace_existing=True,
        )
        scheduler.add_job(
            smart_pipeline.run_scheduled_analyses,
            args=["daily"],
            trigger="cron",
            hour=7,
            minute=30,
            id="smart_analysis_daily",
            replace_existing=True,
        )
        scheduler.add_job(
            smart_pipeline.generate_scheduled_smart_digests,
            args=["daily"],
            trigger="cron",
            hour=8,
            minute=15,
            id="smart_digest_daily",
            replace_existing=True,
        )
        scheduler.add_job(
            smart_pipeline.run_scheduled_analyses,
            args=["weekly"],
            trigger="cron",
            day_of_week="mon",
            hour=7,
            minute=30,
            id="smart_analysis_weekly",
            replace_existing=True,
        )
        scheduler.add_job(
            smart_pipeline.generate_scheduled_smart_digests,
            args=["weekly"],
            trigger="cron",
            day_of_week="mon",
            hour=8,
            minute=15,
            id="smart_digest_weekly",
            replace_existing=True,
        )
        scheduler.add_job(
            smart_pipeline.adjust_strategies,
            trigger="cron",
            day_of_week="sun",
            hour=3,
            minute=0,
            id="smart_strategy_adjust",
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
