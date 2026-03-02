from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import desc, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user
from app.database import get_session
from app.models import Article, Subscription, SubscriptionArticle, User

router = APIRouter(prefix="/api/subscriptions", tags=["subscriptions"])


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _iso(dt: Optional[datetime]) -> Optional[str]:
    return dt.isoformat() if dt else None


def _split_keywords(raw: Optional[str]) -> list[str]:
    if not raw:
        return []
    return [kw.strip() for kw in raw.split(",") if kw.strip()]


def _parse_json_array(raw: Optional[str], *, lowercase: bool = False) -> list[str]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return []
    if not isinstance(parsed, list):
        return []
    result: list[str] = []
    for item in parsed:
        v = str(item).strip()
        if v:
            result.append(v.lower() if lowercase else v)
    return result


def _dump_json_array(values: Optional[list[str]], *, lowercase: bool = False) -> Optional[str]:
    if values is None:
        return None
    cleaned = [v.lower() if lowercase else v for v in (s.strip() for s in values) if v]
    return json.dumps(cleaned, ensure_ascii=True) if cleaned else None


def _serialize_article(article: Article) -> dict[str, Any]:
    return {
        "id": article.id,
        "country": article.country,
        "language": article.language,
        "agency": article.agency,
        "category": article.category,
        "title": article.title,
        "url": article.url,
        "summary": article.summary,
        "ai_summary": article.ai_summary,
        "published_at": _iso(article.published_at),
        "fetched_at": _iso(article.fetched_at),
    }


def _serialize_subscription(sub: Subscription) -> dict[str, Any]:
    return {
        "id": sub.id,
        "user_id": sub.user_id,
        "name": sub.name,
        "query_keywords": sub.query_keywords,
        "query_prompt": sub.query_prompt,
        "source_filter": _parse_json_array(sub.source_filter),
        "category_filter": _parse_json_array(sub.category_filter, lowercase=True),
        "country_filter": _parse_json_array(sub.country_filter, lowercase=True),
        "digest_schedule": sub.digest_schedule,
        "max_articles": sub.max_articles,
        "last_processed_at": _iso(sub.last_processed_at),
        "is_active": sub.is_active,
        "created_at": _iso(sub.created_at),
        "updated_at": _iso(sub.updated_at),
    }


async def _get_owned(
    session: AsyncSession, *, subscription_id: int, user_id: int,
) -> Subscription:
    sub = await session.scalar(
        select(Subscription).where(
            Subscription.id == subscription_id,
            Subscription.user_id == user_id,
        )
    )
    if not sub:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subscription not found")
    return sub


def _build_keyword_filter(keywords: list[str]):
    """Build SQLAlchemy OR clause for keyword ILIKE matching on title + summary."""
    conditions = []
    for kw in keywords:
        pattern = f"%{kw}%"
        conditions.append(or_(Article.title.ilike(pattern), Article.summary.ilike(pattern)))
    return or_(*conditions) if conditions else None


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class SubscriptionCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    query_keywords: Optional[str] = None
    query_prompt: Optional[str] = None
    source_filter: Optional[list[str]] = None
    category_filter: Optional[list[str]] = None
    country_filter: Optional[list[str]] = None
    digest_schedule: str = Field(default="daily", max_length=32)
    max_articles: int = Field(default=20, ge=1, le=200)
    is_active: bool = True


class SubscriptionUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=128)
    query_keywords: Optional[str] = None
    query_prompt: Optional[str] = None
    source_filter: Optional[list[str]] = None
    category_filter: Optional[list[str]] = None
    country_filter: Optional[list[str]] = None
    digest_schedule: Optional[str] = Field(default=None, max_length=32)
    max_articles: Optional[int] = Field(default=None, ge=1, le=200)
    is_active: Optional[bool] = None


class TestRequest(BaseModel):
    query_keywords: Optional[str] = None
    source_filter: Optional[list[str]] = None
    category_filter: Optional[list[str]] = None
    country_filter: Optional[list[str]] = None
    limit: int = Field(default=20, ge=1, le=100)


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@router.get("")
async def list_subscriptions(
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    rows = (
        await session.scalars(
            select(Subscription)
            .where(Subscription.user_id == current_user.id)
            .order_by(desc(Subscription.updated_at), desc(Subscription.id))
        )
    ).all()
    return {"items": [_serialize_subscription(r) for r in rows], "total": len(rows)}


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_subscription(
    payload: SubscriptionCreate,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    sub = Subscription(
        user_id=current_user.id,
        name=payload.name.strip(),
        query_keywords=(payload.query_keywords or "").strip() or None,
        query_prompt=(payload.query_prompt or "").strip() or None,
        source_filter=_dump_json_array(payload.source_filter),
        category_filter=_dump_json_array(payload.category_filter, lowercase=True),
        country_filter=_dump_json_array(payload.country_filter, lowercase=True),
        digest_schedule=payload.digest_schedule.strip(),
        max_articles=payload.max_articles,
        is_active=payload.is_active,
    )
    session.add(sub)
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(status_code=409, detail="A subscription with this name already exists")
    await session.refresh(sub)
    return _serialize_subscription(sub)


@router.get("/{subscription_id}")
async def get_subscription(
    subscription_id: int,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    sub = await _get_owned(session, subscription_id=subscription_id, user_id=current_user.id)
    return _serialize_subscription(sub)


@router.patch("/{subscription_id}")
async def update_subscription(
    subscription_id: int,
    payload: SubscriptionUpdate,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    sub = await _get_owned(session, subscription_id=subscription_id, user_id=current_user.id)

    if payload.name is not None:
        sub.name = payload.name.strip()
    if payload.query_keywords is not None:
        sub.query_keywords = payload.query_keywords.strip() or None
    if payload.query_prompt is not None:
        sub.query_prompt = payload.query_prompt.strip() or None
    if payload.source_filter is not None:
        sub.source_filter = _dump_json_array(payload.source_filter)
    if payload.category_filter is not None:
        sub.category_filter = _dump_json_array(payload.category_filter, lowercase=True)
    if payload.country_filter is not None:
        sub.country_filter = _dump_json_array(payload.country_filter, lowercase=True)
    if payload.digest_schedule is not None:
        sub.digest_schedule = payload.digest_schedule.strip()
    if payload.max_articles is not None:
        sub.max_articles = payload.max_articles
    if payload.is_active is not None:
        sub.is_active = payload.is_active

    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(status_code=409, detail="Update conflicts with existing subscription")
    await session.refresh(sub)
    return _serialize_subscription(sub)


@router.delete("/{subscription_id}")
async def deactivate_subscription(
    subscription_id: int,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    sub = await _get_owned(session, subscription_id=subscription_id, user_id=current_user.id)
    sub.is_active = False
    await session.commit()
    return {"detail": "Subscription deactivated"}


@router.get("/{subscription_id}/articles")
async def get_subscription_articles(
    subscription_id: int,
    limit: int = Query(default=50, ge=1, le=200),
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    sub = await _get_owned(session, subscription_id=subscription_id, user_id=current_user.id)

    rows = (
        await session.execute(
            select(SubscriptionArticle, Article)
            .join(Article, SubscriptionArticle.article_id == Article.id)
            .where(SubscriptionArticle.subscription_id == sub.id)
            .order_by(desc(SubscriptionArticle.matched_at), desc(SubscriptionArticle.id))
            .limit(limit)
        )
    ).all()

    return {
        "subscription": _serialize_subscription(sub),
        "items": [
            {
                "matched_at": _iso(link.matched_at),
                "relevance_score": link.relevance_score,
                "ai_summary": link.ai_summary,
                "article": _serialize_article(article),
            }
            for link, article in rows
        ],
        "total": len(rows),
    }


@router.post("/{subscription_id}/test")
async def test_subscription(
    subscription_id: int,
    payload: Optional[TestRequest] = None,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    sub = await _get_owned(session, subscription_id=subscription_id, user_id=current_user.id)

    raw_keywords = (payload.query_keywords if payload and payload.query_keywords else sub.query_keywords)
    keywords = _split_keywords(raw_keywords)
    if not keywords:
        raise HTTPException(status_code=400, detail="No keywords provided for test")

    source_filter = (
        payload.source_filter if payload and payload.source_filter is not None
        else _parse_json_array(sub.source_filter)
    )
    category_filter = (
        payload.category_filter if payload and payload.category_filter is not None
        else _parse_json_array(sub.category_filter, lowercase=True)
    )
    country_filter = (
        payload.country_filter if payload and payload.country_filter is not None
        else _parse_json_array(sub.country_filter, lowercase=True)
    )
    limit = payload.limit if payload else 20

    where = []
    if source_filter:
        where.append(Article.agency.in_(source_filter))
    if category_filter:
        where.append(Article.category.in_(category_filter))
    if country_filter:
        where.append(Article.country.in_(country_filter))

    kw_filter = _build_keyword_filter(keywords)
    if kw_filter is not None:
        where.append(kw_filter)

    q = (
        select(Article)
        .where(*where)
        .order_by(desc(func.coalesce(Article.published_at, Article.fetched_at)), desc(Article.id))
        .limit(limit)
    )
    articles = (await session.scalars(q)).all()

    return {
        "keywords_used": keywords,
        "filters": {
            "source": source_filter,
            "category": category_filter,
            "country": country_filter,
        },
        "matched_count": len(articles),
        "items": [_serialize_article(a) for a in articles],
    }
