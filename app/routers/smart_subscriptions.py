"""API router for LLM-driven smart subscriptions."""

from __future__ import annotations

import json
import logging
from datetime import datetime
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.smart_client import SmartAIClient
from app.ai.smart_pipeline import SmartPipeline
from app.auth import get_current_user
from app.database import get_session
from app.models import (
    Article,
    Digest,
    SmartMatchedArticle,
    SmartSubscription,
    SourceRegistry,
    TopicAnalysis,
    User,
)

router = APIRouter(prefix="/api/smart-subscriptions", tags=["smart-subscriptions"])
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _iso(dt: Optional[datetime]) -> Optional[str]:
    return dt.isoformat() if dt else None


def _safe_json_loads(raw: Optional[str]) -> Any:
    if not raw:
        return None
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return None


def _serialize_smart_sub(sub: SmartSubscription) -> dict[str, Any]:
    return {
        "id": sub.id,
        "user_id": sub.user_id,
        "name": sub.name,
        "user_query": sub.user_query,
        "user_context": sub.user_context,
        "analysis_strategy": _safe_json_loads(sub.analysis_strategy),
        "source_weights": _safe_json_loads(sub.source_weights),
        "is_active": sub.is_active,
        "auto_adjust": sub.auto_adjust,
        "notification_threshold": sub.notification_threshold,
        "max_articles_per_digest": sub.max_articles_per_digest,
        "digest_schedule": sub.digest_schedule,
        "last_strategy_update": _iso(sub.last_strategy_update),
        "last_analysis_at": _iso(sub.last_analysis_at),
        "last_processed_at": _iso(sub.last_processed_at),
        "created_at": _iso(sub.created_at),
        "updated_at": _iso(sub.updated_at),
    }


def _serialize_article(article: Article) -> dict[str, Any]:
    return {
        "id": article.id,
        "country": article.country,
        "language": article.language,
        "agency": article.agency,
        "category": article.category,
        "platform": article.platform,
        "title": article.title,
        "url": article.url,
        "summary": article.summary,
        "ai_summary": article.ai_summary,
        "published_at": _iso(article.published_at),
        "fetched_at": _iso(article.fetched_at),
    }


async def _get_owned(
    session: AsyncSession, *, sub_id: int, user_id: int,
) -> SmartSubscription:
    sub = await session.scalar(
        select(SmartSubscription).where(
            SmartSubscription.id == sub_id,
            SmartSubscription.user_id == user_id,
        )
    )
    if not sub:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Smart subscription not found",
        )
    return sub


def _get_smart_pipeline(request: Request) -> SmartPipeline:
    pipeline = getattr(request.app.state, "smart_pipeline", None)
    if pipeline is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Smart pipeline not initialised",
        )
    return pipeline


async def _build_source_catalog(session: AsyncSession) -> str:
    """Build a text catalogue of available sources for the LLM planner."""
    rows = (
        await session.scalars(
            select(SourceRegistry)
            .where(SourceRegistry.is_enabled.is_(True))
            .order_by(SourceRegistry.tier, SourceRegistry.name)
        )
    ).all()

    if not rows:
        return "(no sources registered)"

    lines: list[str] = []
    for r in rows:
        lines.append(f"{r.name} | {r.platform} | {r.category} | tier {r.tier}")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class SmartSubscriptionCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    user_query: str = Field(min_length=5, max_length=2000)
    user_context: Optional[str] = Field(default=None, max_length=5000)
    digest_schedule: str = Field(default="daily", max_length=32)
    notification_threshold: float = Field(default=0.7, ge=0.0, le=1.0)
    max_articles_per_digest: int = Field(default=20, ge=1, le=200)
    auto_adjust: bool = True


class SmartSubscriptionUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=128)
    user_context: Optional[str] = Field(default=None, max_length=5000)
    digest_schedule: Optional[str] = Field(default=None, max_length=32)
    notification_threshold: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    max_articles_per_digest: Optional[int] = Field(default=None, ge=1, le=200)
    auto_adjust: Optional[bool] = None
    is_active: Optional[bool] = None


class FeedbackRequest(BaseModel):
    feedback: str = Field(min_length=1, max_length=2000)


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@router.get("")
async def list_smart_subscriptions(
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    rows = (
        await session.scalars(
            select(SmartSubscription)
            .where(SmartSubscription.user_id == current_user.id)
            .order_by(desc(SmartSubscription.updated_at), desc(SmartSubscription.id))
        )
    ).all()
    return {"items": [_serialize_smart_sub(r) for r in rows], "total": len(rows)}


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_smart_subscription(
    payload: SmartSubscriptionCreate,
    request: Request,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    # Build source catalogue for LLM
    source_catalog = await _build_source_catalog(session)

    # LLM source planning
    smart_client = SmartAIClient()
    strategy = await smart_client.plan_sources(
        user_query=payload.user_query,
        user_context=payload.user_context,
        source_catalog=source_catalog,
    )

    # Compute initial weights
    weights: dict[str, float] = {}
    sources_cfg = strategy.get("sources", {})
    for src in sources_cfg.get("priority_high", []):
        weights[src] = 1.0
    for src in sources_cfg.get("priority_medium", []):
        weights[src] = 0.7
    for src in sources_cfg.get("priority_low", []):
        weights[src] = 0.4

    sub = SmartSubscription(
        user_id=current_user.id,
        name=payload.name.strip(),
        user_query=payload.user_query.strip(),
        user_context=(payload.user_context or "").strip() or None,
        analysis_strategy=json.dumps(strategy, ensure_ascii=False),
        source_weights=json.dumps(weights, ensure_ascii=False) if weights else None,
        digest_schedule=payload.digest_schedule.strip(),
        notification_threshold=payload.notification_threshold,
        max_articles_per_digest=payload.max_articles_per_digest,
        auto_adjust=payload.auto_adjust,
    )
    session.add(sub)
    await session.commit()
    await session.refresh(sub)
    return _serialize_smart_sub(sub)


@router.get("/{sub_id}")
async def get_smart_subscription(
    sub_id: int,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    sub = await _get_owned(session, sub_id=sub_id, user_id=current_user.id)
    return _serialize_smart_sub(sub)


@router.patch("/{sub_id}")
async def update_smart_subscription(
    sub_id: int,
    payload: SmartSubscriptionUpdate,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    sub = await _get_owned(session, sub_id=sub_id, user_id=current_user.id)

    if payload.name is not None:
        sub.name = payload.name.strip()
    if payload.user_context is not None:
        sub.user_context = payload.user_context.strip() or None
    if payload.digest_schedule is not None:
        sub.digest_schedule = payload.digest_schedule.strip()
    if payload.notification_threshold is not None:
        sub.notification_threshold = payload.notification_threshold
    if payload.max_articles_per_digest is not None:
        sub.max_articles_per_digest = payload.max_articles_per_digest
    if payload.auto_adjust is not None:
        sub.auto_adjust = payload.auto_adjust
    if payload.is_active is not None:
        sub.is_active = payload.is_active

    await session.commit()
    await session.refresh(sub)
    return _serialize_smart_sub(sub)


@router.delete("/{sub_id}")
async def deactivate_smart_subscription(
    sub_id: int,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    sub = await _get_owned(session, sub_id=sub_id, user_id=current_user.id)
    sub.is_active = False
    await session.commit()
    return {"detail": "Smart subscription deactivated"}


@router.post("/{sub_id}/replan")
async def replan_strategy(
    sub_id: int,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    sub = await _get_owned(session, sub_id=sub_id, user_id=current_user.id)
    source_catalog = await _build_source_catalog(session)

    smart_client = SmartAIClient()
    new_strategy = await smart_client.plan_sources(
        user_query=sub.user_query,
        user_context=sub.user_context,
        source_catalog=source_catalog,
    )

    # Save old to history
    history: list[Any] = []
    if sub.strategy_history:
        try:
            history = json.loads(sub.strategy_history)
        except (json.JSONDecodeError, TypeError):
            history = []

    old_strategy = _safe_json_loads(sub.analysis_strategy)
    if old_strategy:
        from datetime import timezone as _tz
        history.append({
            "strategy": old_strategy,
            "replaced_at": datetime.now(_tz.utc).isoformat(),
        })
    history = history[-10:]

    # Recompute weights
    weights: dict[str, float] = {}
    sources_cfg = new_strategy.get("sources", {})
    for src in sources_cfg.get("priority_high", []):
        weights[src] = 1.0
    for src in sources_cfg.get("priority_medium", []):
        weights[src] = 0.7
    for src in sources_cfg.get("priority_low", []):
        weights[src] = 0.4

    sub.analysis_strategy = json.dumps(new_strategy, ensure_ascii=False)
    sub.source_weights = json.dumps(weights, ensure_ascii=False) if weights else None
    sub.strategy_history = json.dumps(history, ensure_ascii=False) if history else None

    from datetime import timezone as _tz
    sub.last_strategy_update = datetime.now(_tz.utc)

    await session.commit()
    await session.refresh(sub)
    return _serialize_smart_sub(sub)


@router.get("/{sub_id}/articles")
async def get_matched_articles(
    sub_id: int,
    limit: int = Query(default=50, ge=1, le=200),
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    sub = await _get_owned(session, sub_id=sub_id, user_id=current_user.id)
    rows = (
        await session.execute(
            select(SmartMatchedArticle, Article)
            .join(Article, SmartMatchedArticle.article_id == Article.id)
            .where(SmartMatchedArticle.smart_subscription_id == sub.id)
            .order_by(
                desc(SmartMatchedArticle.matched_at),
                desc(SmartMatchedArticle.id),
            )
            .limit(limit)
        )
    ).all()

    return {
        "subscription": _serialize_smart_sub(sub),
        "items": [
            {
                "matched_at": _iso(link.matched_at),
                "relevance_score": link.relevance_score,
                "match_reason": link.match_reason,
                "key_entities": _safe_json_loads(link.key_entities),
                "sentiment": link.sentiment,
                "ai_summary": link.ai_summary,
                "article": _serialize_article(article),
            }
            for link, article in rows
        ],
        "total": len(rows),
    }


@router.get("/{sub_id}/analysis")
async def get_latest_analysis(
    sub_id: int,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    sub = await _get_owned(session, sub_id=sub_id, user_id=current_user.id)
    analysis = await session.scalar(
        select(TopicAnalysis)
        .where(TopicAnalysis.smart_subscription_id == sub.id)
        .order_by(desc(TopicAnalysis.created_at))
        .limit(1)
    )
    if not analysis:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No analysis found",
        )
    return {
        "id": analysis.id,
        "smart_subscription_id": analysis.smart_subscription_id,
        "period_start": _iso(analysis.period_start),
        "period_end": _iso(analysis.period_end),
        "analysis_result": _safe_json_loads(analysis.analysis_result),
        "timeline": _safe_json_loads(analysis.timeline),
        "key_events": _safe_json_loads(analysis.key_events),
        "trends": _safe_json_loads(analysis.trends),
        "stance_analysis": _safe_json_loads(analysis.stance_analysis),
        "predictions": _safe_json_loads(analysis.predictions),
        "confidence": analysis.confidence,
        "article_count": analysis.article_count,
        "created_at": _iso(analysis.created_at),
    }


@router.post("/{sub_id}/analysis")
async def trigger_analysis(
    sub_id: int,
    request: Request,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    await _get_owned(session, sub_id=sub_id, user_id=current_user.id)
    pipeline = _get_smart_pipeline(request)
    analysis_id = await pipeline.run_analysis(sub_id)
    if not analysis_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No matched articles to analyse",
        )
    return {"analysis_id": analysis_id}


@router.get("/{sub_id}/history")
async def get_assessment_history(
    sub_id: int,
    limit: int = Query(default=50, ge=1, le=200),
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Return the assessment_history time series for tracking analysis changes."""
    sub = await _get_owned(session, sub_id=sub_id, user_id=current_user.id)
    history = _safe_json_loads(sub.assessment_history) or []
    # Most recent first, apply limit
    history = list(reversed(history))[:limit]
    strategy = _safe_json_loads(sub.analysis_strategy) or {}
    analysis_config = strategy.get("analysis_config")
    return {
        "subscription_id": sub.id,
        "analysis_config": analysis_config,
        "items": history,
        "total": len(history),
    }


@router.get("/{sub_id}/digests")
async def list_digests(
    sub_id: int,
    limit: int = Query(default=10, ge=1, le=50),
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    sub = await _get_owned(session, sub_id=sub_id, user_id=current_user.id)
    rows = (
        await session.scalars(
            select(Digest)
            .where(Digest.smart_subscription_id == sub.id)
            .order_by(desc(Digest.generated_at))
            .limit(limit)
        )
    ).all()
    return {
        "items": [
            {
                "id": d.id,
                "title": d.title,
                "article_count": d.article_count,
                "period_start": _iso(d.period_start),
                "period_end": _iso(d.period_end),
                "generated_at": _iso(d.generated_at),
            }
            for d in rows
        ],
        "total": len(rows),
    }


@router.post("/{sub_id}/digest")
async def trigger_digest(
    sub_id: int,
    request: Request,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    await _get_owned(session, sub_id=sub_id, user_id=current_user.id)
    pipeline = _get_smart_pipeline(request)
    digest_id = await pipeline.generate_smart_digest(sub_id)
    if not digest_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No matched articles for digest generation",
        )
    return {"digest_id": digest_id}


@router.post("/{sub_id}/feedback")
async def submit_feedback(
    sub_id: int,
    payload: FeedbackRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    sub = await _get_owned(session, sub_id=sub_id, user_id=current_user.id)
    pipeline = _get_smart_pipeline(request)

    # Trigger strategy adjustment with user feedback
    from app.ai.smart_pipeline import _parse_strategy, _parse_weights

    strategy = _parse_strategy(sub.analysis_strategy)
    from datetime import timedelta, timezone as _tz

    now = datetime.now(_tz.utc)
    week_ago = now - timedelta(days=7)

    matched_rows = (
        await session.scalars(
            select(SmartMatchedArticle).where(
                SmartMatchedArticle.smart_subscription_id == sub.id,
                SmartMatchedArticle.matched_at >= week_ago,
            )
        )
    ).all()

    total = len(matched_rows)
    scores = [r.relevance_score for r in matched_rows]
    avg_score = sum(scores) / total if total else 0.0

    performance_data = {
        "period_days": 7,
        "total_matched": total,
        "avg_relevance": round(avg_score, 3),
        "high_relevance_count": sum(1 for s in scores if s >= 0.8),
        "low_relevance_count": sum(1 for s in scores if s < 0.4),
        "source_hit_rates": {},
    }

    smart_client = pipeline.smart_client
    new_strategy = await smart_client.adjust_strategy(
        current_strategy=strategy,
        performance_data=performance_data,
        feedback=payload.feedback,
    )

    # Save
    history: list[Any] = []
    if sub.strategy_history:
        try:
            history = json.loads(sub.strategy_history)
        except (json.JSONDecodeError, TypeError):
            history = []
    history.append({"strategy": strategy, "replaced_at": now.isoformat()})
    history = history[-10:]

    sub.analysis_strategy = json.dumps(new_strategy, ensure_ascii=False)
    sub.strategy_history = json.dumps(history, ensure_ascii=False)
    sub.last_strategy_update = now

    # Recompute weights
    weights: dict[str, float] = {}
    sources_cfg = new_strategy.get("sources", {})
    for src in sources_cfg.get("priority_high", []):
        weights[src] = 1.0
    for src in sources_cfg.get("priority_medium", []):
        weights[src] = 0.7
    for src in sources_cfg.get("priority_low", []):
        weights[src] = 0.4
    sub.source_weights = json.dumps(weights, ensure_ascii=False) if weights else None

    await session.commit()
    await session.refresh(sub)
    return {
        "detail": "Strategy adjusted based on feedback",
        "subscription": _serialize_smart_sub(sub),
    }
