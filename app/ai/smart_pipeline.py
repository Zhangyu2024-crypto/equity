"""Smart subscription pipeline — orchestrates semantic matching, multi-source
analysis, digest generation, and strategy adjustment.

Runs as scheduled jobs in parallel with the existing ``AIPipeline``.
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
    SmartMatchedArticle,
    SmartSubscription,
    TopicAnalysis,
    User,
)

from .dedup import dedup_by_content_hash, dedup_cross_subscription
from .smart_client import SmartAIClient

logger = logging.getLogger(__name__)


def _parse_strategy(raw: str) -> dict[str, Any]:
    """Safely parse the analysis_strategy JSON column."""
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return {}


def _parse_weights(raw: Optional[str]) -> dict[str, float]:
    """Safely parse the source_weights JSON column."""
    if not raw:
        return {}
    try:
        data = json.loads(raw)
        return {str(k): float(v) for k, v in data.items()} if isinstance(data, dict) else {}
    except (json.JSONDecodeError, TypeError, ValueError):
        return {}


class SmartPipeline:
    """Orchestrates the smart-subscription lifecycle:
    matching → analysis → digest → strategy adjustment.
    """

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        smart_client: Optional[SmartAIClient] = None,
    ) -> None:
        self.session_factory = session_factory
        self.smart_client = smart_client or SmartAIClient()

    # ==================================================================
    # 1. Matching
    # ==================================================================

    async def process_smart_subscriptions(self) -> dict[str, Any]:
        """Main entry — process all active smart subscriptions."""
        async with self.session_factory() as session:
            subs = (
                await session.scalars(
                    select(SmartSubscription).where(
                        SmartSubscription.is_active.is_(True),
                    )
                )
            ).all()

        total_matched = 0
        errors = 0
        for sub in subs:
            try:
                matched = await self._process_smart_subscription(sub.id)
                total_matched += matched
            except Exception:
                logger.exception("Smart pipeline error for subscription %d", sub.id)
                errors += 1

        logger.info(
            "Smart pipeline finished: %d subscriptions, %d matched, %d errors",
            len(subs), total_matched, errors,
        )
        return {
            "subscriptions_processed": len(subs),
            "total_matched": total_matched,
            "errors": errors,
        }

    async def _process_smart_subscription(self, sub_id: int) -> int:
        """Process a single smart subscription:
        candidate selection → LLM match → dedup → store.
        """
        async with self.session_factory() as session:
            sub = await session.get(SmartSubscription, sub_id)
            if not sub or not sub.is_active:
                return 0

            strategy = _parse_strategy(sub.analysis_strategy)
            weights = _parse_weights(sub.source_weights)

            candidates = await self._select_smart_candidates(session, sub, strategy)
            if not candidates:
                sub.last_processed_at = datetime.now(timezone.utc)
                await session.commit()
                return 0

            payload = [a.to_dict() for a in candidates]

            # LLM semantic matching
            match_results = await self.smart_client.smart_match_articles(
                user_query=sub.user_query,
                strategy=strategy,
                source_weights=weights,
                articles=payload,
            )

            # Dedup
            match_results = dedup_cross_subscription(match_results)

            # Filter to matches above threshold
            matched = [
                r for r in match_results
                if r.get("is_match")
                and float(r.get("relevance_score") or 0) >= sub.notification_threshold
            ]

            # Sort by score, limit
            matched = sorted(
                matched,
                key=lambda r: float(r.get("relevance_score") or 0),
                reverse=True,
            )[:sub.max_articles_per_digest]

            # Store
            stored = 0
            for row in matched:
                aid = int(row["article_id"])
                existing = await session.scalar(
                    select(SmartMatchedArticle).where(
                        SmartMatchedArticle.smart_subscription_id == sub.id,
                        SmartMatchedArticle.article_id == aid,
                    )
                )
                if existing:
                    continue

                entities = row.get("key_entities", [])
                link = SmartMatchedArticle(
                    smart_subscription_id=sub.id,
                    article_id=aid,
                    relevance_score=float(row.get("relevance_score") or 0),
                    match_reason=str(row.get("reason") or "").strip() or None,
                    key_entities=json.dumps(entities, ensure_ascii=False) if entities else None,
                    sentiment=str(row.get("sentiment") or "").strip() or None,
                    ai_summary=str(row.get("ai_summary") or "").strip() or None,
                    matched_at=datetime.now(timezone.utc),
                )
                session.add(link)
                stored += 1

            sub.last_processed_at = datetime.now(timezone.utc)
            await session.commit()

        logger.info(
            "Smart sub %d: %d candidates, %d matched, %d stored",
            sub_id, len(candidates), len(matched), stored,
        )
        return stored

    async def _select_smart_candidates(
        self,
        session: AsyncSession,
        sub: SmartSubscription,
        strategy: dict[str, Any],
    ) -> list[Article]:
        """SQL pre-filter using keywords/sources/platforms/languages from strategy."""
        where: list[Any] = []

        # Incremental: only articles newer than last_processed_at
        if sub.last_processed_at:
            where.append(
                func.coalesce(Article.published_at, Article.fetched_at)
                > sub.last_processed_at
            )

        # Keyword pre-filter
        keywords = strategy.get("keywords", [])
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

        # Source (agency) filter from strategy
        sources_cfg = strategy.get("sources", {})
        all_sources = (
            sources_cfg.get("priority_high", [])
            + sources_cfg.get("priority_medium", [])
            + sources_cfg.get("priority_low", [])
        )
        if all_sources:
            where.append(Article.agency.in_(all_sources))

        # Language filter
        languages = strategy.get("languages", [])
        if languages:
            where.append(Article.language.in_([lang.lower() for lang in languages]))

        # Platform filter
        platforms = strategy.get("platforms", [])
        if platforms:
            where.append(Article.platform.in_([p.lower() for p in platforms]))

        q = (
            select(Article)
            .order_by(
                desc(func.coalesce(Article.published_at, Article.fetched_at)),
                desc(Article.id),
            )
            .limit(200)
        )
        if where:
            q = q.where(and_(*where))

        return list((await session.scalars(q)).all())

    # ==================================================================
    # 2. Analysis
    # ==================================================================

    async def run_analysis(
        self, sub_id: int, *, period_hours: int = 24,
    ) -> Optional[int]:
        """Run multi-source analysis for a subscription. Returns TopicAnalysis ID."""
        now = datetime.now(timezone.utc)
        period_start = now - timedelta(hours=period_hours)

        async with self.session_factory() as session:
            sub = await session.get(SmartSubscription, sub_id)
            if not sub or not sub.is_active:
                return None

            strategy = _parse_strategy(sub.analysis_strategy)
            analysis_config = strategy.get("analysis_config")

            # Fetch matched articles in the window
            rows = (
                await session.execute(
                    select(SmartMatchedArticle, Article)
                    .join(Article, SmartMatchedArticle.article_id == Article.id)
                    .where(
                        SmartMatchedArticle.smart_subscription_id == sub.id,
                        SmartMatchedArticle.matched_at >= period_start,
                    )
                    .order_by(desc(SmartMatchedArticle.relevance_score))
                )
            ).all()

            if not rows:
                return None

            # Build article dicts with match metadata
            articles_for_analysis = []
            for link, article in rows:
                articles_for_analysis.append({
                    "id": article.id,
                    "title": article.title,
                    "summary": article.summary or "",
                    "agency": article.agency,
                    "platform": article.platform,
                    "published_at": (
                        article.published_at.isoformat()
                        if article.published_at else None
                    ),
                    "relevance_score": link.relevance_score,
                    "sentiment": link.sentiment,
                    "key_entities": link.key_entities,
                })

            # Temporal clustering
            clusters = self._temporal_clustering(articles_for_analysis)
            clusters_json = json.dumps(clusters, ensure_ascii=False, indent=2)

            # LLM analysis (adaptive)
            analysis = await self.smart_client.analyze_topic(
                user_query=sub.user_query,
                clusters_json=clusters_json,
                period_start=period_start.isoformat(),
                period_end=now.isoformat(),
                analysis_config=analysis_config,
            )

            # Extract sections for backward-compatible field population
            sections = analysis.get("sections", {})

            # Build legacy fields from sections when matching keys exist
            timeline_data = sections.get("timeline", [])
            key_events_data = sections.get("key_events", [])
            trends_data = sections.get("trends")
            stance_data = sections.get("stance_analysis")
            predictions_data = sections.get("predictions")

            record = TopicAnalysis(
                smart_subscription_id=sub.id,
                period_start=period_start,
                period_end=now,
                timeline=json.dumps(
                    timeline_data if isinstance(timeline_data, list) else [],
                    ensure_ascii=False,
                ),
                key_events=json.dumps(
                    key_events_data if isinstance(key_events_data, list) else [],
                    ensure_ascii=False,
                ),
                trends=json.dumps(trends_data, ensure_ascii=False) if trends_data else None,
                stance_analysis=json.dumps(stance_data, ensure_ascii=False) if stance_data else None,
                predictions=json.dumps(predictions_data, ensure_ascii=False) if predictions_data else None,
                analysis_result=json.dumps(analysis, ensure_ascii=False),
                confidence=float(analysis["confidence"]) if analysis.get("confidence") else None,
                article_count=len(articles_for_analysis),
            )
            session.add(record)
            sub.last_analysis_at = now

            # Append tracking_snapshot to assessment_history
            tracking = analysis.get("tracking_snapshot")
            if tracking:
                history: list[Any] = []
                if sub.assessment_history:
                    try:
                        history = json.loads(sub.assessment_history)
                    except (json.JSONDecodeError, TypeError):
                        history = []
                history.append({
                    "timestamp": now.isoformat(),
                    "tracking_snapshot": tracking,
                    "confidence": analysis.get("confidence"),
                    "article_count": len(articles_for_analysis),
                })
                # Keep last 50 entries
                history = history[-50:]
                sub.assessment_history = json.dumps(history, ensure_ascii=False)

            await session.flush()
            analysis_id = record.id
            await session.commit()

        logger.info(
            "Analysis %d created for smart sub %d (%d articles)",
            analysis_id, sub_id, len(articles_for_analysis),
        )
        return analysis_id

    async def run_scheduled_analyses(self, schedule: str) -> dict[str, Any]:
        """Run analyses for all active smart subscriptions matching the schedule."""
        period_map = {"hourly": 1, "daily": 24, "weekly": 168}
        period_hours = period_map.get(schedule, 24)

        async with self.session_factory() as session:
            subs = (
                await session.scalars(
                    select(SmartSubscription).where(
                        SmartSubscription.is_active.is_(True),
                        SmartSubscription.digest_schedule == schedule,
                    )
                )
            ).all()

        analysed = 0
        errors = 0
        for sub in subs:
            try:
                analysis_id = await self.run_analysis(
                    sub.id, period_hours=period_hours,
                )
                if analysis_id:
                    analysed += 1
            except Exception:
                logger.exception(
                    "Scheduled analysis failed for smart sub %d", sub.id,
                )
                errors += 1

        logger.info(
            "Smart %s analyses: %d subs, %d analysed, %d errors",
            schedule, len(subs), analysed, errors,
        )
        return {
            "schedule": schedule,
            "subscriptions": len(subs),
            "analysed": analysed,
            "errors": errors,
        }

    @staticmethod
    def _temporal_clustering(
        articles: list[dict[str, Any]],
        window_hours: int = 4,
    ) -> list[dict[str, Any]]:
        """Group articles into temporal clusters (pure Python, no LLM)."""
        # Sort by published_at
        sorted_articles = sorted(
            articles,
            key=lambda a: a.get("published_at") or "9999",
        )

        clusters: list[dict[str, Any]] = []
        current_cluster: dict[str, Any] | None = None

        for article in sorted_articles:
            pub = article.get("published_at")
            if not pub:
                # Articles without timestamp go into the last cluster
                if current_cluster:
                    current_cluster["articles"].append(article)
                continue

            if current_cluster is None:
                current_cluster = {
                    "window_start": pub,
                    "window_end": pub,
                    "articles": [article],
                    "sources": [article.get("agency", "")],
                }
                clusters.append(current_cluster)
                continue

            # Check if within window
            try:
                from datetime import datetime as _dt
                t_current = _dt.fromisoformat(current_cluster["window_start"])
                t_article = _dt.fromisoformat(pub)
                delta = abs((t_article - t_current).total_seconds())
            except (ValueError, TypeError):
                delta = 0

            if delta <= window_hours * 3600:
                current_cluster["articles"].append(article)
                current_cluster["window_end"] = pub
                src = article.get("agency", "")
                if src and src not in current_cluster["sources"]:
                    current_cluster["sources"].append(src)
            else:
                current_cluster = {
                    "window_start": pub,
                    "window_end": pub,
                    "articles": [article],
                    "sources": [article.get("agency", "")],
                }
                clusters.append(current_cluster)

        return clusters

    # ==================================================================
    # 3. Digest generation
    # ==================================================================

    async def generate_smart_digest(
        self, sub_id: int, *, period_hours: int = 24,
    ) -> Optional[int]:
        """Generate a smart digest for a subscription. Returns Digest ID."""
        now = datetime.now(timezone.utc)
        period_start = now - timedelta(hours=period_hours)

        async with self.session_factory() as session:
            sub = await session.get(SmartSubscription, sub_id)
            if not sub or not sub.is_active:
                return None

            strategy = _parse_strategy(sub.analysis_strategy)
            analysis_config = strategy.get("analysis_config")

            # Get latest analysis if available
            latest_analysis = await session.scalar(
                select(TopicAnalysis)
                .where(
                    TopicAnalysis.smart_subscription_id == sub.id,
                    TopicAnalysis.period_end >= period_start,
                )
                .order_by(desc(TopicAnalysis.created_at))
                .limit(1)
            )

            # Prefer the adaptive analysis_result; fall back to legacy fields
            analysis_dict: dict[str, Any] = {}
            if latest_analysis:
                if latest_analysis.analysis_result:
                    try:
                        analysis_dict = json.loads(latest_analysis.analysis_result)
                    except (json.JSONDecodeError, TypeError):
                        analysis_dict = {}
                if not analysis_dict:
                    analysis_dict = {
                        "timeline": json.loads(latest_analysis.timeline) if latest_analysis.timeline else [],
                        "key_events": json.loads(latest_analysis.key_events) if latest_analysis.key_events else [],
                        "trends": json.loads(latest_analysis.trends) if latest_analysis.trends else None,
                        "stance_analysis": json.loads(latest_analysis.stance_analysis) if latest_analysis.stance_analysis else None,
                        "predictions": json.loads(latest_analysis.predictions) if latest_analysis.predictions else None,
                    }

            # Matched articles in window
            rows = (
                await session.execute(
                    select(SmartMatchedArticle, Article)
                    .join(Article, SmartMatchedArticle.article_id == Article.id)
                    .where(
                        SmartMatchedArticle.smart_subscription_id == sub.id,
                        SmartMatchedArticle.matched_at >= period_start,
                    )
                    .order_by(
                        desc(SmartMatchedArticle.relevance_score),
                        desc(SmartMatchedArticle.matched_at),
                    )
                    .limit(sub.max_articles_per_digest)
                )
            ).all()

            if not rows:
                return None

            article_dicts = [article.to_dict() for _link, article in rows]
            article_dicts = dedup_by_content_hash(article_dicts)

            # User language
            user = await session.get(User, sub.user_id)
            language = user.language if user else "en"

            # Generate via LLM
            content = await self.smart_client.generate_smart_digest(
                user_query=sub.user_query,
                analysis_json=json.dumps(analysis_dict, ensure_ascii=False, indent=2),
                articles_json=json.dumps(article_dicts, ensure_ascii=False),
                language=language,
                analysis_config=analysis_config,
            )

            # Extract title
            title = sub.name
            for line in content.splitlines():
                stripped = line.strip().lstrip("#").strip()
                if stripped:
                    title = stripped[:500]
                    break

            digest = Digest(
                user_id=sub.user_id,
                smart_subscription_id=sub.id,
                title=title,
                content=content,
                article_count=len(article_dicts),
                period_start=period_start,
                period_end=now,
                generated_at=now,
            )
            session.add(digest)
            await session.flush()

            for idx, ad in enumerate(article_dicts):
                da = DigestArticle(
                    digest_id=digest.id,
                    article_id=int(ad["id"]),
                    display_order=idx,
                )
                session.add(da)

            await session.commit()
            digest_id = digest.id

        logger.info(
            "Smart digest %d for sub %d (%d articles)",
            digest_id, sub_id, len(article_dicts),
        )
        return digest_id

    async def generate_scheduled_smart_digests(self, schedule: str) -> dict[str, Any]:
        """Generate digests for all smart subscriptions matching the schedule."""
        period_map = {"hourly": 1, "daily": 24, "weekly": 168}
        period_hours = period_map.get(schedule, 24)

        async with self.session_factory() as session:
            subs = (
                await session.scalars(
                    select(SmartSubscription).where(
                        SmartSubscription.is_active.is_(True),
                        SmartSubscription.digest_schedule == schedule,
                    )
                )
            ).all()

        generated = 0
        errors = 0
        for sub in subs:
            try:
                digest_id = await self.generate_smart_digest(
                    sub.id, period_hours=period_hours,
                )
                if digest_id:
                    generated += 1
            except Exception:
                logger.exception(
                    "Smart digest failed for subscription %d", sub.id,
                )
                errors += 1

        logger.info(
            "Smart %s digests: %d subs, %d generated, %d errors",
            schedule, len(subs), generated, errors,
        )
        return {
            "schedule": schedule,
            "subscriptions": len(subs),
            "generated": generated,
            "errors": errors,
        }

    # ==================================================================
    # 4. Strategy adjustment
    # ==================================================================

    async def adjust_strategies(self) -> dict[str, Any]:
        """Adjust strategies for all auto_adjust subscriptions."""
        async with self.session_factory() as session:
            subs = (
                await session.scalars(
                    select(SmartSubscription).where(
                        SmartSubscription.is_active.is_(True),
                        SmartSubscription.auto_adjust.is_(True),
                    )
                )
            ).all()

        adjusted = 0
        errors = 0
        for sub in subs:
            try:
                ok = await self._adjust_single(sub.id)
                if ok:
                    adjusted += 1
            except Exception:
                logger.exception(
                    "Strategy adjust failed for subscription %d", sub.id,
                )
                errors += 1

        logger.info(
            "Strategy adjustment: %d subs, %d adjusted, %d errors",
            len(subs), adjusted, errors,
        )
        return {
            "subscriptions": len(subs),
            "adjusted": adjusted,
            "errors": errors,
        }

    async def _adjust_single(self, sub_id: int) -> bool:
        """Adjust strategy for a single subscription."""
        now = datetime.now(timezone.utc)
        week_ago = now - timedelta(days=7)

        async with self.session_factory() as session:
            sub = await session.get(SmartSubscription, sub_id)
            if not sub or not sub.is_active:
                return False

            strategy = _parse_strategy(sub.analysis_strategy)

            # Compute performance data over the past 7 days
            matched_rows = (
                await session.scalars(
                    select(SmartMatchedArticle).where(
                        SmartMatchedArticle.smart_subscription_id == sub.id,
                        SmartMatchedArticle.matched_at >= week_ago,
                    )
                )
            ).all()

            if not matched_rows:
                return False

            total = len(matched_rows)
            scores = [r.relevance_score for r in matched_rows]
            avg_score = sum(scores) / total if total else 0.0
            high = sum(1 for s in scores if s >= 0.8)
            low = sum(1 for s in scores if s < 0.4)

            # Per-source hit rates
            source_hits: dict[str, list[float]] = {}
            for row in matched_rows:
                # We need the article's agency; load it
                article = await session.get(Article, row.article_id)
                if article:
                    agency = article.agency
                    source_hits.setdefault(agency, []).append(row.relevance_score)

            source_hit_rates = {
                src: round(sum(s) / len(s), 3)
                for src, s in source_hits.items()
            }

            performance_data = {
                "period_days": 7,
                "total_matched": total,
                "avg_relevance": round(avg_score, 3),
                "high_relevance_count": high,
                "low_relevance_count": low,
                "source_hit_rates": source_hit_rates,
            }

            new_strategy = await self.smart_client.adjust_strategy(
                current_strategy=strategy,
                performance_data=performance_data,
                feedback=None,
            )

            # Save old strategy to history
            history: list[Any] = []
            if sub.strategy_history:
                try:
                    history = json.loads(sub.strategy_history)
                except (json.JSONDecodeError, TypeError):
                    history = []
            history.append({
                "strategy": strategy,
                "replaced_at": now.isoformat(),
            })
            # Keep last 10 entries
            history = history[-10:]

            sub.analysis_strategy = json.dumps(new_strategy, ensure_ascii=False)
            sub.strategy_history = json.dumps(history, ensure_ascii=False)
            sub.last_strategy_update = now

            # Recompute source weights from new strategy
            new_weights = self._compute_weights(new_strategy)
            sub.source_weights = json.dumps(new_weights, ensure_ascii=False)

            await session.commit()

        logger.info("Adjusted strategy for smart sub %d", sub_id)
        return True

    @staticmethod
    def _compute_weights(strategy: dict[str, Any]) -> dict[str, float]:
        """Derive source weights from priority tiers."""
        weights: dict[str, float] = {}
        sources = strategy.get("sources", {})
        for src in sources.get("priority_high", []):
            weights[src] = 1.0
        for src in sources.get("priority_medium", []):
            weights[src] = 0.7
        for src in sources.get("priority_low", []):
            weights[src] = 0.4
        return weights
