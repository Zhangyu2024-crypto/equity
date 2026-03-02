from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user
from app.database import get_session
from app.models import Article, Digest, DigestArticle, Subscription, User

router = APIRouter(prefix="/api/digests", tags=["digests"])


def _iso(dt: Optional[datetime]) -> Optional[str]:
    return dt.isoformat() if dt else None


def _serialize_digest(d: Digest, *, include_content: bool = False) -> dict[str, Any]:
    result: dict[str, Any] = {
        "id": d.id,
        "user_id": d.user_id,
        "subscription_id": d.subscription_id,
        "title": d.title,
        "article_count": d.article_count,
        "period_start": _iso(d.period_start),
        "period_end": _iso(d.period_end),
        "generated_at": _iso(d.generated_at),
    }
    if include_content:
        result["content"] = d.content
    return result


@router.get("")
async def list_digests(
    subscription_id: Optional[int] = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    q = (
        select(Digest)
        .where(Digest.user_id == current_user.id)
        .order_by(desc(Digest.generated_at), desc(Digest.id))
        .limit(limit)
    )
    if subscription_id is not None:
        q = q.where(Digest.subscription_id == subscription_id)

    rows = (await session.scalars(q)).all()
    return {
        "items": [_serialize_digest(d) for d in rows],
        "total": len(rows),
    }


@router.get("/{digest_id}")
async def get_digest(
    digest_id: int,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    digest = await session.scalar(
        select(Digest).where(
            Digest.id == digest_id,
            Digest.user_id == current_user.id,
        )
    )
    if not digest:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Digest not found")

    # Fetch linked articles
    rows = (
        await session.execute(
            select(DigestArticle, Article)
            .join(Article, DigestArticle.article_id == Article.id)
            .where(DigestArticle.digest_id == digest.id)
            .order_by(DigestArticle.display_order)
        )
    ).all()

    return {
        **_serialize_digest(digest, include_content=True),
        "articles": [
            {
                "display_order": link.display_order,
                "id": article.id,
                "title": article.title,
                "url": article.url,
                "agency": article.agency,
                "category": article.category,
                "summary": article.summary,
                "ai_summary": article.ai_summary,
                "published_at": _iso(article.published_at),
            }
            for link, article in rows
        ],
    }


@router.post("/generate", status_code=status.HTTP_202_ACCEPTED)
async def trigger_generate(
    request: Request,
    subscription_id: Optional[int] = Query(default=None),
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    pipeline = getattr(request.app.state, "ai_pipeline", None)
    if pipeline is None:
        raise HTTPException(status_code=503, detail="AI pipeline not initialized")

    if subscription_id is not None:
        # Verify ownership
        sub = await session.scalar(
            select(Subscription).where(
                Subscription.id == subscription_id,
                Subscription.user_id == current_user.id,
            )
        )
        if not sub:
            raise HTTPException(status_code=404, detail="Subscription not found")

        digest_id = await pipeline.generate_digest_for_subscription(subscription_id)
        return {
            "detail": "Digest generated" if digest_id else "No articles to digest",
            "digest_id": digest_id,
        }

    # Generate for all user's active subscriptions
    subs = (
        await session.scalars(
            select(Subscription).where(
                Subscription.user_id == current_user.id,
                Subscription.is_active.is_(True),
            )
        )
    ).all()

    results = []
    for sub in subs:
        try:
            digest_id = await pipeline.generate_digest_for_subscription(sub.id)
            results.append({"subscription_id": sub.id, "digest_id": digest_id})
        except Exception as exc:
            results.append({"subscription_id": sub.id, "error": str(exc)})

    return {"detail": "Generation complete", "results": results}
