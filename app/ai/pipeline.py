"""AI processing pipeline — orchestrates candidate selection, semantic
matching, cross-subscription dedup, and digest generation.

The pipeline is designed to run as a scheduled job after each RSS refresh
cycle.  It processes all active subscriptions incrementally, using
``last_processed_at`` as a cursor to avoid re-processing articles.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from sqlalchemy import and_, desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models import (
    Article,
    Digest,
    DigestArticle,
    Subscription,
    SubscriptionArticle,
    User,
)

from .client import AIClient
from .dedup import dedup_by_content_hash, dedup_cross_subscription

logger = logging.getLogger(__name__)


def _parse_json_list(raw: Optional[str]) -> list[str]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return []
    return [str(v).strip() for v in parsed if str(v).strip()] if isinstance(parsed, list) else []


def _split_keywords(raw: Optional[str]) -> list[str]:
    if not raw:
        return []
    return [kw.strip() for kw in raw.split(",") if kw.strip()]


class AIPipeline:
    """Coordinates AI matching and digest generation for all subscriptions."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        ai_client: Optional[AIClient] = None,
    ) -> None:
        self.session_factory = session_factory
        self.ai = ai_client or AIClient()

    # ------------------------------------------------------------------
    # 1. Process new articles for all active subscriptions
    # ------------------------------------------------------------------

    async def process_new_articles(self) -> dict[str, Any]:
        """Main entry point — called by the scheduler after RSS refresh."""
        async with self.session_factory() as session:
            subs = (
                await session.scalars(
                    select(Subscription).where(Subscription.is_active.is_(True))
                )
            ).all()

        total_matched = 0
        errors = 0
        for sub in subs:
            try:
                matched = await self._process_subscription(sub.id)
                total_matched += matched
            except Exception:
                logger.exception("Pipeline error for subscription %d", sub.id)
                errors += 1

        logger.info(
            "AI pipeline finished: %d subscriptions, %d matched, %d errors",
            len(subs), total_matched, errors,
        )
        return {
            "subscriptions_processed": len(subs),
            "total_matched": total_matched,
            "errors": errors,
        }

    async def _process_subscription(self, subscription_id: int) -> int:
        """Process a single subscription: candidate selection → AI match → store."""
        async with self.session_factory() as session:
            sub = await session.get(Subscription, subscription_id)
            if not sub or not sub.is_active:
                return 0

            candidates = await self._select_candidates(session, sub)
            if not candidates:
                sub.last_processed_at = datetime.now(timezone.utc)
                await session.commit()
                return 0

            # Prepare payload for AI matching
            payload = [a.to_dict() for a in candidates]

            # AI semantic matching
            match_results = await self.ai.match_articles(
                query_prompt=sub.query_prompt,
                query_keywords=sub.query_keywords,
                articles=payload,
            )

            # Cross-subscription dedup
            match_results = dedup_cross_subscription(match_results)

            # Filter to actual matches
            matched = [r for r in match_results if r.get("is_match")]

            # Respect max_articles
            matched = sorted(
                matched,
                key=lambda r: float(r.get("relevance_score") or 0),
                reverse=True,
            )[:sub.max_articles]

            # Store results
            stored = 0
            for row in matched:
                aid = int(row["article_id"])
                # Check if already linked
                existing = await session.scalar(
                    select(SubscriptionArticle).where(
                        SubscriptionArticle.subscription_id == sub.id,
                        SubscriptionArticle.article_id == aid,
                    )
                )
                if existing:
                    continue

                link = SubscriptionArticle(
                    subscription_id=sub.id,
                    article_id=aid,
                    relevance_score=float(row.get("relevance_score") or 0),
                    ai_summary=str(row.get("ai_summary") or "").strip() or None,
                    matched_at=datetime.now(timezone.utc),
                )
                session.add(link)
                stored += 1

            sub.last_processed_at = datetime.now(timezone.utc)
            await session.commit()

        logger.info(
            "Subscription %d (%s): %d candidates, %d matched, %d stored",
            subscription_id, sub.name, len(candidates), len(matched), stored,
        )
        return stored

    async def _select_candidates(
        self, session: AsyncSession, sub: Subscription,
    ) -> list[Article]:
        """SQL pre-filtering: keyword ILIKE + source/category/country filters."""
        where = []

        # Only process articles newer than last_processed_at
        if sub.last_processed_at:
            where.append(
                func.coalesce(Article.published_at, Article.fetched_at)
                > sub.last_processed_at
            )

        # Source filter
        sources = _parse_json_list(sub.source_filter)
        if sources:
            where.append(Article.agency.in_(sources))

        # Category filter
        categories = _parse_json_list(sub.category_filter)
        if categories:
            where.append(Article.category.in_([c.lower() for c in categories]))

        # Country filter
        countries = _parse_json_list(sub.country_filter)
        if countries:
            where.append(Article.country.in_([c.lower() for c in countries]))

        # Keyword pre-filter (OR across title + summary)
        keywords = _split_keywords(sub.query_keywords)
        if keywords:
            kw_conditions = []
            for kw in keywords:
                pattern = f"%{kw}%"
                kw_conditions.append(
                    or_(
                        Article.title.ilike(pattern),
                        Article.summary.ilike(pattern),
                    )
                )
            where.append(or_(*kw_conditions))

        q = (
            select(Article)
            .order_by(
                desc(func.coalesce(Article.published_at, Article.fetched_at)),
                desc(Article.id),
            )
            .limit(200)  # Hard cap to control AI costs
        )
        if where:
            q = q.where(and_(*where))

        return list((await session.scalars(q)).all())

    # ------------------------------------------------------------------
    # 2. Digest generation
    # ------------------------------------------------------------------

    async def generate_digest_for_subscription(
        self, subscription_id: int, *, period_hours: int = 24,
    ) -> Optional[int]:
        """Generate a digest for a single subscription. Returns digest ID or None."""
        now = datetime.now(timezone.utc)
        period_start = now - timedelta(hours=period_hours)

        async with self.session_factory() as session:
            sub = await session.get(Subscription, subscription_id)
            if not sub or not sub.is_active:
                return None

            # Fetch matched articles in the time window
            rows = (
                await session.execute(
                    select(SubscriptionArticle, Article)
                    .join(Article, SubscriptionArticle.article_id == Article.id)
                    .where(
                        SubscriptionArticle.subscription_id == sub.id,
                        SubscriptionArticle.matched_at >= period_start,
                    )
                    .order_by(
                        desc(SubscriptionArticle.relevance_score),
                        desc(SubscriptionArticle.matched_at),
                    )
                    .limit(sub.max_articles)
                )
            ).all()

            if not rows:
                return None

            # Content-hash dedup
            article_dicts = [article.to_dict() for _link, article in rows]
            article_dicts = dedup_by_content_hash(article_dicts)

            # Get user language for digest generation
            user = await session.get(User, sub.user_id)
            language = user.language if user else "en"

            # Generate digest content via AI
            digest_content = await self.ai.generate_digest(article_dicts, language)

            # Extract title (first markdown heading or first line)
            title = sub.name
            for line in digest_content.splitlines():
                stripped = line.strip().lstrip("#").strip()
                if stripped:
                    title = stripped[:500]
                    break

            digest = Digest(
                user_id=sub.user_id,
                subscription_id=sub.id,
                title=title,
                content=digest_content,
                article_count=len(article_dicts),
                period_start=period_start,
                period_end=now,
                generated_at=now,
            )
            session.add(digest)
            await session.flush()

            # Link articles to digest
            for idx, ad in enumerate(article_dicts):
                da = DigestArticle(
                    digest_id=digest.id,
                    article_id=int(ad["id"]),
                    display_order=idx,
                )
                session.add(da)

            await session.commit()

        logger.info(
            "Generated digest %d for subscription %d (%d articles)",
            digest.id, subscription_id, len(article_dicts),
        )
        return digest.id

    async def generate_scheduled_digests(self, schedule: str) -> dict[str, Any]:
        """Generate digests for all active subscriptions with the given schedule."""
        period_map = {
            "hourly": 1,
            "daily": 24,
            "weekly": 168,
        }
        period_hours = period_map.get(schedule, 24)

        async with self.session_factory() as session:
            subs = (
                await session.scalars(
                    select(Subscription).where(
                        Subscription.is_active.is_(True),
                        Subscription.digest_schedule == schedule,
                    )
                )
            ).all()

        generated = 0
        errors = 0
        for sub in subs:
            try:
                digest_id = await self.generate_digest_for_subscription(
                    sub.id, period_hours=period_hours,
                )
                if digest_id:
                    generated += 1
            except Exception:
                logger.exception("Digest generation failed for subscription %d", sub.id)
                errors += 1

        logger.info(
            "Scheduled %s digests: %d subs, %d generated, %d errors",
            schedule, len(subs), generated, errors,
        )
        return {
            "schedule": schedule,
            "subscriptions": len(subs),
            "generated": generated,
            "errors": errors,
        }
