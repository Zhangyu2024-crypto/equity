from __future__ import annotations

import json
import math
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import RedirectResponse
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user, get_current_user_optional
from app.config import settings
from app.database import get_session
from app.models import (
    Article,
    Digest,
    DigestArticle,
    SmartMatchedArticle,
    SmartSubscription,
    Subscription,
    SubscriptionArticle,
    TopicAnalysis,
    User,
)
from app.regions import (
    get_countries_for_region,
    get_region,
    get_region_display,
    get_region_sort_order,
)

router = APIRouter()

# Category display metadata: code -> (label, emoji)
CATEGORY_META: dict[str, tuple[str, str]] = {
    "world": ("World", "\U0001f30d"),
    "business": ("Business", "\U0001f4bc"),
    "technology": ("Technology", "\U0001f4bb"),
    "politics": ("Politics", "\U0001f3db\ufe0f"),
}


def _normalize_param(value: Optional[str]) -> Optional[str]:
    """Return a cleaned query-string value, or *None* if empty / 'all'."""
    if not value:
        return None
    cleaned = value.strip()
    if not cleaned or cleaned.lower() == "all":
        return None
    return cleaned.lower()


@router.get("/", name="home")
async def home(
    request: Request,
    category: Optional[str] = Query(default=None),
    agency: Optional[str] = Query(default=None),
    region: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=settings.default_page_size, ge=1),
    session: AsyncSession = Depends(get_session),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    page_size = min(page_size, settings.max_page_size)
    selected_category = _normalize_param(category) or "all"
    selected_agency = _normalize_param(agency) or "all"
    selected_region = _normalize_param(region) or "all"

    # Resolve country codes belonging to the selected region
    region_countries: list[str] = []
    if selected_region != "all":
        region_countries = get_countries_for_region(selected_region)

    where_clauses = []
    if selected_category != "all":
        where_clauses.append(Article.category == selected_category)
    if selected_agency != "all":
        where_clauses.append(Article.agency == selected_agency)
    if region_countries:
        where_clauses.append(Article.country.in_(region_countries))

    # Total count
    count_q = select(func.count(Article.id))
    if where_clauses:
        count_q = count_q.where(*where_clauses)
    total: int = int((await session.scalar(count_q)) or 0)

    # Articles page
    q = (
        select(Article)
        .order_by(
            desc(func.coalesce(Article.published_at, Article.fetched_at)),
            desc(Article.id),
        )
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    if where_clauses:
        q = q.where(*where_clauses)
    articles = (await session.scalars(q)).all()

    # Distinct categories in database
    db_categories = (
        await session.scalars(
            select(Article.category).distinct().order_by(Article.category)
        )
    ).all()

    # Distinct sources (agencies), optionally narrowed by category and region
    agency_q = select(Article.agency).distinct().order_by(Article.agency)
    if selected_category != "all":
        agency_q = agency_q.where(Article.category == selected_category)
    if region_countries:
        agency_q = agency_q.where(Article.country.in_(region_countries))
    agencies = (await session.scalars(agency_q)).all()

    # Build region list from actual data in the database
    db_countries = (
        await session.scalars(select(Article.country).distinct())
    ).all()
    region_set: dict[str, tuple[str, str, int]] = {}
    for cc in db_countries:
        rkey = get_region(cc)
        if rkey not in region_set:
            display_name, emoji = get_region_display(rkey)
            sort_order = get_region_sort_order(rkey)
            region_set[rkey] = (display_name, emoji, sort_order)
    # Sort by sort_order
    available_regions = sorted(region_set.items(), key=lambda x: x[1][2])

    total_pages = max(1, math.ceil(total / page_size)) if total else 1
    templates = request.app.state.templates
    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "articles": articles,
            "categories": db_categories,
            "category_meta": CATEGORY_META,
            "agencies": agencies,
            "selected_category": selected_category,
            "selected_agency": selected_agency,
            "selected_region": selected_region,
            "available_regions": available_regions,
            "get_region": get_region,
            "get_region_display": get_region_display,
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": total_pages,
            "current_user": current_user,
        },
    )


@router.get("/login", name="login_page")
async def login_page(
    request: Request,
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    if current_user:
        return RedirectResponse(url=str(request.url_for("home")), status_code=303)
    templates = request.app.state.templates
    return templates.TemplateResponse(
        "login.html", {"request": request, "current_user": None},
    )


@router.get("/register", name="register_page")
async def register_page(
    request: Request,
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    if current_user:
        return RedirectResponse(url=str(request.url_for("home")), status_code=303)
    templates = request.app.state.templates
    return templates.TemplateResponse(
        "register.html", {"request": request, "current_user": None},
    )


@router.get("/dashboard", name="dashboard_page")
async def dashboard_page(
    request: Request,
    session: AsyncSession = Depends(get_session),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    if not current_user:
        templates = request.app.state.templates
        return templates.TemplateResponse(
            "dashboard.html",
            {
                "request": request,
                "current_user": None,
                "subscriptions": [],
            },
        )
    subscriptions = (
        await session.scalars(
            select(Subscription)
            .where(Subscription.user_id == current_user.id)
            .order_by(desc(Subscription.updated_at), desc(Subscription.id))
        )
    ).all()

    smart_subs = (
        await session.scalars(
            select(SmartSubscription)
            .where(SmartSubscription.user_id == current_user.id)
            .order_by(desc(SmartSubscription.updated_at), desc(SmartSubscription.id))
        )
    ).all()

    templates = request.app.state.templates
    return templates.TemplateResponse(
        "dashboard.html",
        {
            "request": request,
            "current_user": current_user,
            "subscriptions": subscriptions,
            "smart_subs": smart_subs,
        },
    )


@router.get("/subscriptions/{subscription_id}", name="subscription_detail_page")
async def subscription_detail_page(
    subscription_id: int,
    request: Request,
    session: AsyncSession = Depends(get_session),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    if not current_user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subscription not found")
    subscription = await session.scalar(
        select(Subscription).where(
            Subscription.id == subscription_id,
            Subscription.user_id == current_user.id,
        )
    )
    if not subscription:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subscription not found")

    matched_rows = (
        await session.execute(
            select(SubscriptionArticle, Article)
            .join(Article, SubscriptionArticle.article_id == Article.id)
            .where(SubscriptionArticle.subscription_id == subscription.id)
            .order_by(desc(SubscriptionArticle.matched_at), desc(SubscriptionArticle.id))
            .limit(30)
        )
    ).all()

    templates = request.app.state.templates
    return templates.TemplateResponse(
        "subscription_detail.html",
        {
            "request": request,
            "current_user": current_user,
            "subscription": subscription,
            "matched_articles": [
                {"link": link, "article": article} for link, article in matched_rows
            ],
        },
    )


@router.get("/digests/{digest_id}", name="digest_view_page")
async def digest_view_page(
    digest_id: int,
    request: Request,
    session: AsyncSession = Depends(get_session),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    if not current_user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Digest not found")
    digest = await session.scalar(
        select(Digest).where(
            Digest.id == digest_id,
            Digest.user_id == current_user.id,
        )
    )
    if not digest:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Digest not found")

    rows = (
        await session.execute(
            select(DigestArticle, Article)
            .join(Article, DigestArticle.article_id == Article.id)
            .where(DigestArticle.digest_id == digest.id)
            .order_by(DigestArticle.display_order)
        )
    ).all()

    templates = request.app.state.templates
    return templates.TemplateResponse(
        "digest_view.html",
        {
            "request": request,
            "current_user": current_user,
            "digest": digest,
            "digest_articles": [
                {"link": link, "article": article} for link, article in rows
            ],
        },
    )


def _safe_json(raw: Optional[str]):
    if not raw:
        return None
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return None


@router.get("/smart", name="smart_list_page")
async def smart_list_page(
    request: Request,
    session: AsyncSession = Depends(get_session),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    """AI Intelligence Center - Smart Subscriptions list page."""
    if not current_user:
        # Show empty state for non-authenticated users
        templates = request.app.state.templates
        return templates.TemplateResponse(
            "smart_list.html",
            {
                "request": request,
                "current_user": None,
                "smart_subs": [],
                "stats": {
                    "total": 0,
                    "active": 0,
                    "recent_analyses": 0,
                },
            },
        )

    smart_subs = (
        await session.scalars(
            select(SmartSubscription)
            .where(SmartSubscription.user_id == current_user.id)
            .order_by(desc(SmartSubscription.created_at))
        )
    ).all()

    # Stats
    total_count = len(smart_subs)
    active_count = sum(1 for s in smart_subs if s.is_active)

    # Recent activity (last 7 days)
    seven_days_ago = datetime.now(timezone.utc) - timedelta(days=7)
    recent_analyses = await session.scalar(
        select(func.count(TopicAnalysis.id))
        .join(SmartSubscription, TopicAnalysis.smart_subscription_id == SmartSubscription.id)
        .where(
            SmartSubscription.user_id == current_user.id,
            TopicAnalysis.created_at >= seven_days_ago,
        )
    )

    templates = request.app.state.templates
    return templates.TemplateResponse(
        "smart_list.html",
        {
            "request": request,
            "current_user": current_user,
            "smart_subs": smart_subs,
            "stats": {
                "total": total_count,
                "active": active_count,
                "recent_analyses": recent_analyses or 0,
            },
        },
    )


@router.get("/smart/create", name="smart_create_page")
async def smart_create_page(
    request: Request,
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    """Create new smart subscription page."""
    templates = request.app.state.templates
    return templates.TemplateResponse(
        "smart_create.html",
        {
            "request": request,
            "current_user": current_user,
        },
    )


@router.get("/smart/{sub_id}", name="smart_detail_page")
async def smart_detail_page(
    sub_id: int,
    request: Request,
    session: AsyncSession = Depends(get_session),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    if not current_user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Smart subscription not found")
    sub = await session.scalar(
        select(SmartSubscription).where(
            SmartSubscription.id == sub_id,
            SmartSubscription.user_id == current_user.id,
        )
    )
    if not sub:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Smart subscription not found")

    # Matched articles (latest 30)
    matched_rows = (
        await session.execute(
            select(SmartMatchedArticle, Article)
            .join(Article, SmartMatchedArticle.article_id == Article.id)
            .where(SmartMatchedArticle.smart_subscription_id == sub.id)
            .order_by(
                desc(SmartMatchedArticle.relevance_score),
                desc(SmartMatchedArticle.matched_at),
            )
            .limit(30)
        )
    ).all()

    # Latest analysis
    latest_analysis = await session.scalar(
        select(TopicAnalysis)
        .where(TopicAnalysis.smart_subscription_id == sub.id)
        .order_by(desc(TopicAnalysis.created_at))
        .limit(1)
    )

    # Recent digests
    digests = (
        await session.scalars(
            select(Digest)
            .where(Digest.smart_subscription_id == sub.id)
            .order_by(desc(Digest.generated_at))
            .limit(10)
        )
    ).all()

    # Parse strategy for display
    strategy = _safe_json(sub.analysis_strategy) or {}
    analysis_config = strategy.get("analysis_config")

    # Parse analysis result
    analysis_result = None
    if latest_analysis and latest_analysis.analysis_result:
        analysis_result = _safe_json(latest_analysis.analysis_result)

    # Assessment history
    assessment_history = _safe_json(sub.assessment_history) or []

    templates = request.app.state.templates
    return templates.TemplateResponse(
        "smart_detail.html",
        {
            "request": request,
            "current_user": current_user,
            "sub": sub,
            "strategy": strategy,
            "analysis_config": analysis_config,
            "matched_articles": [
                {"link": link, "article": article} for link, article in matched_rows
            ],
            "latest_analysis": latest_analysis,
            "analysis_result": analysis_result,
            "digests": digests,
            "assessment_history": assessment_history,
        },
    )
