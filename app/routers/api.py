from __future__ import annotations

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel
from sqlalchemy import desc, func, select

from app.config import settings
from app.database import AsyncSessionLocal
from app.models import Article

router = APIRouter(prefix="/api", tags=["api"])


class RefreshRequest(BaseModel):
    source: Optional[str] = None
    country: Optional[str] = None


def _iso(dt: Optional[datetime]) -> Optional[str]:
    return dt.isoformat() if dt else None


@router.get("/articles")
async def list_articles(
    country: Optional[str] = Query(default=None),
    agency: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    platform: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=settings.default_page_size, ge=1),
):
    page_size = min(page_size, settings.max_page_size)
    where = []
    if country:
        where.append(Article.country == country.strip().lower())
    if agency:
        where.append(Article.agency == agency.strip())
    if category:
        where.append(Article.category == category.strip().lower())
    if platform:
        where.append(Article.platform == platform.strip().lower())

    async with AsyncSessionLocal() as session:
        count_q = select(func.count(Article.id))
        if where:
            count_q = count_q.where(*where)
        total: int = int((await session.scalar(count_q)) or 0)

        q = (
            select(Article)
            .order_by(
                desc(func.coalesce(Article.published_at, Article.fetched_at)),
                desc(Article.id),
            )
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        if where:
            q = q.where(*where)
        rows = (await session.scalars(q)).all()

    return {
        "items": [
            {
                "id": r.id,
                "country": r.country,
                "language": r.language,
                "agency": r.agency,
                "category": r.category,
                "platform": r.platform,
                "title": r.title,
                "url": r.url,
                "summary": r.summary,
                "published_at": _iso(r.published_at),
                "fetched_at": _iso(r.fetched_at),
                "content_hash": r.content_hash,
            }
            for r in rows
        ],
        "page": page,
        "page_size": page_size,
        "total": total,
    }


@router.get("/categories")
async def list_categories():
    """Return distinct article categories with counts."""
    async with AsyncSessionLocal() as session:
        rows = (
            await session.execute(
                select(Article.category, func.count(Article.id))
                .group_by(Article.category)
                .order_by(Article.category)
            )
        ).all()
    return {"categories": [{"name": r[0], "count": r[1]} for r in rows]}


@router.get("/countries")
async def list_countries():
    """Return distinct country codes with counts."""
    async with AsyncSessionLocal() as session:
        rows = (
            await session.execute(
                select(Article.country, func.count(Article.id))
                .group_by(Article.country)
                .order_by(Article.country)
            )
        ).all()
    return {"countries": [{"code": r[0], "count": r[1]} for r in rows]}


@router.post("/refresh")
async def refresh(request: Request, payload: Optional[RefreshRequest] = None):
    aggregator = request.app.state.aggregator

    if payload and payload.source:
        name = payload.source.strip()
        if name not in aggregator.source_names():
            raise HTTPException(
                status_code=404,
                detail={
                    "error": f"Unknown source '{name}'",
                    "available": aggregator.source_names(),
                },
            )
        result = await aggregator.refresh_source(name)
        return {"results": [result]}

    if payload and payload.country:
        code = payload.country.strip().lower()
        if not code or code == "all":
            results = await aggregator.refresh_all()
            return {"results": results}
        try:
            results = await aggregator.refresh_country(code)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail={"error": str(exc)})
        return {"results": results}

    results = await aggregator.refresh_all()
    return {"results": results}
