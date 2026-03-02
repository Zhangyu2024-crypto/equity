"""Admin panel routes — dashboard, user/source/article/subscription management."""

from __future__ import annotations

import json
import logging
import secrets
from datetime import datetime, timezone
from typing import Any, Optional
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import RedirectResponse
from sqlalchemy import desc, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_admin, hash_password
from app.config import settings
from app.database import get_session
from app.models import (
    Article,
    CustomSource,
    Digest,
    NotificationChannel,
    NotificationLog,
    Subscription,
    User,
)
from app.regions import (
    get_all_regions,
    get_countries_for_region,
    get_region,
    get_region_display,
    get_region_sort_order,
)
from app.sources.base import BaseSource
from app.sources.news._custom_runtime import (
    CustomRssSource,
    deserialize_feeds,
    feeds_to_text,
    is_valid_source_name,
    normalize_source_name,
    parse_feed_lines,
    serialize_feeds,
)
from app.sources.news._tiering import VALID_TIERS
from app.sources.registry import build_sources

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/admin", tags=["admin"])


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _clamp_page_size(page_size: int) -> int:
    return max(1, min(page_size, settings.max_page_size))


def _total_pages(total: int, page_size: int) -> int:
    return max(1, -(-total // page_size)) if total else 1


def _redirect(path: str) -> RedirectResponse:
    return RedirectResponse(url=path, status_code=303)


def _redirect_with_query(path: str, **params: Any) -> RedirectResponse:
    query = {k: str(v) for k, v in params.items() if v is not None and str(v).strip()}
    if not query:
        return _redirect(path)
    return _redirect(f"{path}?{urlencode(query)}")


def _parse_custom_source_form(form: Any) -> tuple[dict[str, Any], list[tuple[str, str]]]:
    """Validate and extract custom source fields from a submitted form."""
    name = normalize_source_name(str(form.get("name") or ""))
    if not is_valid_source_name(name):
        raise ValueError("Name must be 3-64 chars: lowercase letters, digits, underscore.")

    display_name = str(form.get("display_name") or "").strip()
    if not display_name:
        raise ValueError("Display name is required.")

    country = BaseSource.normalize_country(form.get("country"))
    language = BaseSource.normalize_language(form.get("language"))
    category = (str(form.get("category") or "").strip().lower()) or "general"

    try:
        tier = int(str(form.get("tier") or "3").strip())
    except ValueError as exc:
        raise ValueError("Tier must be 1, 2, or 3.") from exc
    if tier not in VALID_TIERS:
        raise ValueError("Tier must be 1, 2, or 3.")

    is_active = str(form.get("is_active") or "").strip().lower() in {"1", "true", "yes", "on"}

    feeds = parse_feed_lines(str(form.get("feeds") or ""), fallback_category=category)
    if not feeds:
        raise ValueError("At least one valid RSS feed URL is required.")

    return {
        "name": name,
        "display_name": display_name,
        "country": country,
        "language": language,
        "category": category,
        "tier": tier,
        "is_active": is_active,
        "feed_config": serialize_feeds(feeds),
    }, feeds


def _builtin_source_names(request: Request) -> set[str]:
    """Return names of built-in (non-custom) sources from the live aggregator."""
    aggregator = getattr(request.app.state, "aggregator", None)
    sources = getattr(aggregator, "sources", None) or []
    return {s.name for s in sources if not getattr(s, "is_custom", False)}


def _parse_json(raw: Optional[str]) -> dict[str, Any]:
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except (json.JSONDecodeError, TypeError):
        return {}


def _templates(request: Request):
    return request.app.state.templates


async def _reload_aggregator_sources(request: Request) -> None:
    """Reload aggregator sources after custom source changes."""
    aggregator = getattr(request.app.state, "aggregator", None)
    reload_fn = getattr(aggregator, "reload_sources", None)
    if callable(reload_fn):
        try:
            await reload_fn()
        except Exception:
            logger.exception("Failed to reload aggregator sources")


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

@router.get("", name="admin_home")
async def admin_home(
    _admin: User = Depends(get_current_admin),
):
    return _redirect("/admin/dashboard")


@router.get("/dashboard", name="admin_dashboard")
async def admin_dashboard(
    request: Request,
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(get_current_admin),
):
    today_start = datetime.now(timezone.utc).replace(
        hour=0, minute=0, second=0, microsecond=0,
    )

    article_total = int(await session.scalar(select(func.count(Article.id))) or 0)
    article_today = int(
        await session.scalar(
            select(func.count(Article.id)).where(Article.fetched_at >= today_start)
        ) or 0
    )
    user_total = int(await session.scalar(select(func.count(User.id))) or 0)
    sub_total = int(await session.scalar(select(func.count(Subscription.id))) or 0)
    digest_total = int(await session.scalar(select(func.count(Digest.id))) or 0)
    aggregator = getattr(request.app.state, "aggregator", None)
    source_total = len(getattr(aggregator, "sources", None) or build_sources())

    # Region distribution
    country_rows = (
        await session.execute(
            select(Article.country, func.count(Article.id))
            .group_by(Article.country)
            .order_by(Article.country)
        )
    ).all()

    region_agg: dict[str, dict[str, Any]] = {}
    for cc, cnt in country_rows:
        rkey = get_region(cc or "intl")
        display, emoji = get_region_display(rkey)
        if rkey not in region_agg:
            region_agg[rkey] = {
                "name": display,
                "emoji": emoji,
                "count": 0,
                "sort": get_region_sort_order(rkey),
            }
        region_agg[rkey]["count"] += int(cnt or 0)

    region_distribution = sorted(
        region_agg.values(), key=lambda r: (-r["count"], r["sort"]),
    )

    # Latest 10 articles
    latest_articles = (
        await session.scalars(
            select(Article)
            .order_by(
                desc(func.coalesce(Article.published_at, Article.fetched_at)),
                desc(Article.id),
            )
            .limit(10)
        )
    ).all()

    return _templates(request).TemplateResponse(
        "admin/dashboard.html",
        {
            "request": request,
            "current_user": admin,
            "stats": {
                "article_total": article_total,
                "article_today": article_today,
                "user_total": user_total,
                "sub_total": sub_total,
                "digest_total": digest_total,
                "source_total": source_total,
            },
            "region_distribution": region_distribution,
            "latest_articles": latest_articles,
        },
    )


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------

@router.get("/users", name="admin_users")
async def admin_users(
    request: Request,
    q: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1),
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(get_current_admin),
):
    page_size = _clamp_page_size(page_size)
    keyword = (q or "").strip()

    where_clauses = []
    if keyword:
        pat = f"%{keyword}%"
        where_clauses.append(or_(User.username.ilike(pat), User.email.ilike(pat)))

    count_q = select(func.count(User.id))
    if where_clauses:
        count_q = count_q.where(*where_clauses)
    total = int(await session.scalar(count_q) or 0)

    user_q = (
        select(User)
        .order_by(desc(User.created_at), desc(User.id))
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    if where_clauses:
        user_q = user_q.where(*where_clauses)
    users = (await session.scalars(user_q)).all()

    return _templates(request).TemplateResponse(
        "admin/users.html",
        {
            "request": request,
            "current_user": admin,
            "users": users,
            "q": keyword,
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": _total_pages(total, page_size),
        },
    )


@router.get("/users/{user_id}", name="admin_user_detail")
async def admin_user_detail(
    user_id: int,
    request: Request,
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(get_current_admin),
):
    user = await session.scalar(select(User).where(User.id == user_id))
    if not user:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")

    subs = (
        await session.scalars(
            select(Subscription)
            .where(Subscription.user_id == user.id)
            .order_by(desc(Subscription.updated_at))
        )
    ).all()

    channels = (
        await session.scalars(
            select(NotificationChannel)
            .where(NotificationChannel.user_id == user.id)
            .order_by(desc(NotificationChannel.created_at))
        )
    ).all()

    return _templates(request).TemplateResponse(
        "admin/user_detail.html",
        {
            "request": request,
            "current_user": admin,
            "detail_user": user,
            "subscriptions": subs,
            "channels": channels,
        },
    )


@router.post("/users/{user_id}/toggle", name="admin_user_toggle")
async def admin_user_toggle(
    user_id: int,
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(get_current_admin),
):
    user = await session.scalar(select(User).where(User.id == user_id))
    if not user:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    if user.id == admin.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Cannot disable your own account")

    user.is_active = not user.is_active
    await session.commit()
    return _redirect("/admin/users")


@router.post("/users/{user_id}/reset-password", name="admin_user_reset_password")
async def admin_user_reset_password(
    user_id: int,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(get_current_admin),
):
    user = await session.scalar(select(User).where(User.id == user_id))
    if not user:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")

    temp_pw = f"Reset-{secrets.token_urlsafe(10)}"
    user.hashed_password = hash_password(temp_pw)
    await session.commit()
    logger.info("Admin reset password for user %s (id=%d) — temp password: %s",
                user.username, user.id, temp_pw)
    return _redirect(f"/admin/users/{user_id}?reset=1")


# ---------------------------------------------------------------------------
# Sources
# ---------------------------------------------------------------------------

@router.get("/sources", name="admin_sources")
async def admin_sources(
    request: Request,
    edit_id: Optional[int] = Query(default=None, ge=1),
    ok: Optional[str] = Query(default=None),
    err: Optional[str] = Query(default=None),
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(get_current_admin),
):
    aggregator = getattr(request.app.state, "aggregator", None)
    raw_sources = list(getattr(aggregator, "sources", []) or build_sources())

    # Single pass: collect tier counts, custom names, and built-in items
    tier_counts = {1: 0, 2: 0, 3: 0}
    runtime_custom_names: set[str] = set()
    built_in_items: list[dict[str, Any]] = []
    for src in raw_sources:
        tier = getattr(src, "tier", 3)
        tier_counts[tier if tier in VALID_TIERS else 3] += 1
        if getattr(src, "is_custom", False):
            runtime_custom_names.add(src.name)
        else:
            rkey = get_region(src.country)
            built_in_items.append({
                "name": src.name,
                "display_name": getattr(src, "display_name", src.name),
                "country": src.country,
                "language": src.language,
                "category": src.category,
                "feed_count": len(getattr(src, "feeds", [])),
                "tier": tier,
                "region": rkey,
                "region_display": get_region_display(rkey),
            })
    built_in_items.sort(key=lambda x: (x["tier"], x["region"], x["name"]))

    # Custom sources from DB
    custom_rows = (
        await session.scalars(select(CustomSource).order_by(CustomSource.name))
    ).all()
    custom_items: list[dict[str, Any]] = []
    for row in custom_rows:
        feeds = deserialize_feeds(row.feed_config)
        custom_items.append({
            "id": row.id,
            "name": row.name,
            "display_name": row.display_name,
            "country": row.country,
            "language": row.language,
            "category": row.category,
            "tier": row.tier,
            "is_active": row.is_active,
            "feed_count": len(feeds),
            "feeds_text": feeds_to_text(feeds),
            "loaded": row.name in runtime_custom_names,
            "region": get_region(row.country),
            "region_display": get_region_display(get_region(row.country)),
        })

    # Edit form: either blank or populated from an existing custom source
    edit_form: dict[str, Any] = {
        "id": None, "name": "", "display_name": "", "country": "us",
        "language": "en", "category": "general", "tier": 3,
        "is_active": True, "feeds_text": "",
    }
    if edit_id:
        selected = next((x for x in custom_items if x["id"] == edit_id), None)
        if selected is not None:
            edit_form = selected

    return _templates(request).TemplateResponse(
        "admin/sources.html",
        {
            "request": request,
            "current_user": admin,
            "sources": built_in_items,
            "custom_sources": custom_items,
            "custom_total": len(custom_items),
            "built_in_total": len(built_in_items),
            "total": len(raw_sources),
            "tier_counts": tier_counts,
            "edit_form": edit_form,
            "custom_ok": ok,
            "custom_error": err,
        },
    )


@router.post("/sources/{name}/refresh", name="admin_source_refresh")
async def admin_source_refresh(
    name: str,
    request: Request,
    _admin: User = Depends(get_current_admin),
):
    aggregator = getattr(request.app.state, "aggregator", None)
    if aggregator is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Aggregator unavailable")
    try:
        result = await aggregator.refresh_source(name)
    except ValueError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc))
    logger.info("Admin manual refresh: %s -> fetched=%s stored=%s",
                name, result.get("fetched"), result.get("stored"))
    return _redirect("/admin/sources")


@router.post("/sources/custom", name="admin_custom_source_create")
async def admin_custom_source_create(
    request: Request,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(get_current_admin),
):
    form = await request.form()
    try:
        payload, _feeds = _parse_custom_source_form(form)
    except ValueError as exc:
        return _redirect_with_query("/admin/sources", err=str(exc))

    # Check collision with built-in sources
    if payload["name"] in _builtin_source_names(request):
        return _redirect_with_query(
            "/admin/sources",
            err=f"Name '{payload['name']}' conflicts with a built-in source.",
        )

    existing = await session.scalar(
        select(CustomSource).where(CustomSource.name == payload["name"])
    )
    if existing:
        return _redirect_with_query(
            "/admin/sources",
            err=f"Custom source '{payload['name']}' already exists.",
        )

    session.add(CustomSource(**payload))
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        return _redirect_with_query(
            "/admin/sources", err="Could not create: uniqueness conflict.",
        )

    await _reload_aggregator_sources(request)
    return _redirect_with_query(
        "/admin/sources", ok=f"Custom source '{payload['name']}' created.",
    )


@router.post("/sources/custom/{source_id}/update", name="admin_custom_source_update")
async def admin_custom_source_update(
    source_id: int,
    request: Request,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(get_current_admin),
):
    row = await session.get(CustomSource, source_id)
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Custom source not found")

    form = await request.form()
    try:
        payload, _feeds = _parse_custom_source_form(form)
    except ValueError as exc:
        return _redirect_with_query("/admin/sources", err=str(exc), edit_id=source_id)

    # Name collision check (if renamed)
    if payload["name"] != row.name:
        if payload["name"] in _builtin_source_names(request):
            return _redirect_with_query(
                "/admin/sources",
                err=f"Name '{payload['name']}' conflicts with a built-in source.",
                edit_id=source_id,
            )
        conflict = await session.scalar(
            select(CustomSource).where(
                CustomSource.name == payload["name"],
                CustomSource.id != source_id,
            )
        )
        if conflict:
            return _redirect_with_query(
                "/admin/sources",
                err=f"Custom source '{payload['name']}' already exists.",
                edit_id=source_id,
            )

    for key, value in payload.items():
        setattr(row, key, value)

    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        return _redirect_with_query(
            "/admin/sources", err="Could not update: uniqueness conflict.",
            edit_id=source_id,
        )

    await _reload_aggregator_sources(request)
    return _redirect_with_query(
        "/admin/sources", ok=f"Custom source '{row.name}' updated.",
    )


@router.post("/sources/custom/{source_id}/delete", name="admin_custom_source_delete")
async def admin_custom_source_delete(
    source_id: int,
    request: Request,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(get_current_admin),
):
    row = await session.get(CustomSource, source_id)
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Custom source not found")
    name = row.name
    await session.delete(row)
    await session.commit()
    await _reload_aggregator_sources(request)
    return _redirect_with_query(
        "/admin/sources", ok=f"Custom source '{name}' deleted.",
    )


@router.post("/sources/custom/test", name="admin_custom_source_test")
async def admin_custom_source_test(
    request: Request,
    _admin: User = Depends(get_current_admin),
):
    """Test a custom source config by fetching feeds and returning sample articles."""
    form = await request.form()
    try:
        payload, feeds = _parse_custom_source_form(form)
        tester = CustomRssSource(
            name=payload["name"],
            display_name=payload["display_name"],
            country=payload["country"],
            language=payload["language"],
            category=payload["category"],
            feeds=feeds,
            tier=payload["tier"],
        )
        items = tester.inject_locale(await tester.fetch())
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    except Exception as exc:
        logger.warning("Feed test failed: %s", exc)
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Feed test failed. Check that the URLs are valid RSS feeds.",
        ) from exc

    return {
        "ok": True,
        "fetched": len(items),
        "sample": [
            {
                "title": str(x.get("title") or "")[:220],
                "url": x.get("url"),
                "category": x.get("category"),
                "published_at": (
                    x["published_at"].isoformat() if x.get("published_at") else None
                ),
            }
            for x in items[:5]
        ],
    }


# ---------------------------------------------------------------------------
# Articles
# ---------------------------------------------------------------------------

@router.get("/articles", name="admin_articles")
async def admin_articles(
    request: Request,
    q: Optional[str] = Query(default=None),
    region: Optional[str] = Query(default=None),
    agency: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1),
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(get_current_admin),
):
    page_size = _clamp_page_size(page_size)
    keyword = (q or "").strip()
    sel_region = (region or "").strip().lower() or "all"
    sel_agency = (agency or "").strip() or "all"
    sel_category = (category or "").strip().lower() or "all"

    where_clauses = []
    if keyword:
        pat = f"%{keyword}%"
        where_clauses.append(or_(Article.title.ilike(pat), Article.summary.ilike(pat)))
    if sel_agency != "all":
        where_clauses.append(Article.agency == sel_agency)
    if sel_category != "all":
        where_clauses.append(Article.category == sel_category)
    if sel_region != "all":
        region_ccs = get_countries_for_region(sel_region)
        if region_ccs:
            where_clauses.append(Article.country.in_(region_ccs))
        else:
            where_clauses.append(Article.country == "__none__")

    count_q = select(func.count(Article.id))
    if where_clauses:
        count_q = count_q.where(*where_clauses)
    total = int(await session.scalar(count_q) or 0)

    art_q = (
        select(Article)
        .order_by(
            desc(func.coalesce(Article.published_at, Article.fetched_at)),
            desc(Article.id),
        )
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    if where_clauses:
        art_q = art_q.where(*where_clauses)
    articles = (await session.scalars(art_q)).all()

    agencies_list = (
        await session.scalars(select(Article.agency).distinct().order_by(Article.agency))
    ).all()
    categories_list = (
        await session.scalars(select(Article.category).distinct().order_by(Article.category))
    ).all()
    region_list = get_all_regions()

    return _templates(request).TemplateResponse(
        "admin/articles.html",
        {
            "request": request,
            "current_user": admin,
            "articles": articles,
            "q": keyword,
            "selected_region": sel_region,
            "selected_agency": sel_agency,
            "selected_category": sel_category,
            "regions": region_list,
            "agencies": agencies_list,
            "categories": categories_list,
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": _total_pages(total, page_size),
            "get_region": get_region,
            "get_region_display": get_region_display,
        },
    )


@router.post("/articles/{article_id}/delete", name="admin_article_delete")
async def admin_article_delete(
    article_id: int,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(get_current_admin),
):
    article = await session.scalar(select(Article).where(Article.id == article_id))
    if not article:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Article not found")
    await session.delete(article)
    await session.commit()
    return _redirect("/admin/articles")


# ---------------------------------------------------------------------------
# Subscriptions
# ---------------------------------------------------------------------------

@router.get("/subscriptions", name="admin_subscriptions")
async def admin_subscriptions(
    request: Request,
    q: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1),
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(get_current_admin),
):
    page_size = _clamp_page_size(page_size)
    keyword = (q or "").strip()

    base = select(Subscription, User).join(User, Subscription.user_id == User.id)
    count_base = (
        select(func.count(Subscription.id))
        .select_from(Subscription)
        .join(User, Subscription.user_id == User.id)
    )

    if keyword:
        pat = f"%{keyword}%"
        filt = or_(Subscription.name.ilike(pat), User.username.ilike(pat))
        base = base.where(filt)
        count_base = count_base.where(filt)

    total = int(await session.scalar(count_base) or 0)
    rows = (
        await session.execute(
            base.order_by(desc(Subscription.updated_at), desc(Subscription.id))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()

    return _templates(request).TemplateResponse(
        "admin/subscriptions.html",
        {
            "request": request,
            "current_user": admin,
            "items": rows,
            "q": keyword,
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": _total_pages(total, page_size),
        },
    )


@router.post("/subscriptions/{sub_id}/toggle", name="admin_subscription_toggle")
async def admin_subscription_toggle(
    sub_id: int,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(get_current_admin),
):
    sub = await session.scalar(select(Subscription).where(Subscription.id == sub_id))
    if not sub:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Subscription not found")
    sub.is_active = not sub.is_active
    await session.commit()
    return _redirect("/admin/subscriptions")


# ---------------------------------------------------------------------------
# Digests
# ---------------------------------------------------------------------------

@router.get("/digests", name="admin_digests")
async def admin_digests(
    request: Request,
    q: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1),
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(get_current_admin),
):
    page_size = _clamp_page_size(page_size)
    keyword = (q or "").strip()

    base = (
        select(Digest, User, Subscription)
        .join(User, Digest.user_id == User.id)
        .outerjoin(Subscription, Digest.subscription_id == Subscription.id)
    )
    count_base = (
        select(func.count(Digest.id))
        .select_from(Digest)
        .join(User, Digest.user_id == User.id)
    )

    if keyword:
        pat = f"%{keyword}%"
        filt = or_(Digest.title.ilike(pat), User.username.ilike(pat))
        base = base.where(filt)
        count_base = count_base.where(filt)

    total = int(await session.scalar(count_base) or 0)
    rows = (
        await session.execute(
            base.order_by(desc(Digest.generated_at), desc(Digest.id))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()

    return _templates(request).TemplateResponse(
        "admin/digests.html",
        {
            "request": request,
            "current_user": admin,
            "items": rows,
            "q": keyword,
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": _total_pages(total, page_size),
        },
    )


@router.post("/digests/{digest_id}/delete", name="admin_digest_delete")
async def admin_digest_delete(
    digest_id: int,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(get_current_admin),
):
    digest = await session.scalar(select(Digest).where(Digest.id == digest_id))
    if not digest:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Digest not found")
    await session.delete(digest)
    await session.commit()
    return _redirect("/admin/digests")


# ---------------------------------------------------------------------------
# Notifications
# ---------------------------------------------------------------------------

@router.get("/notifications", name="admin_notifications")
async def admin_notifications(
    request: Request,
    status_filter: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1),
    session: AsyncSession = Depends(get_session),
    admin: User = Depends(get_current_admin),
):
    page_size = _clamp_page_size(page_size)
    sel_status = (status_filter or "").strip().lower() or "all"

    base = (
        select(NotificationLog, User, NotificationChannel, Digest)
        .join(User, NotificationLog.user_id == User.id)
        .outerjoin(NotificationChannel, NotificationLog.channel_id == NotificationChannel.id)
        .outerjoin(Digest, NotificationLog.digest_id == Digest.id)
    )
    count_base = select(func.count(NotificationLog.id))

    if sel_status != "all":
        base = base.where(NotificationLog.status == sel_status)
        count_base = count_base.where(NotificationLog.status == sel_status)

    total = int(await session.scalar(count_base) or 0)
    rows = (
        await session.execute(
            base.order_by(desc(NotificationLog.created_at), desc(NotificationLog.id))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()

    return _templates(request).TemplateResponse(
        "admin/notifications.html",
        {
            "request": request,
            "current_user": admin,
            "items": rows,
            "status_filter": sel_status,
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": _total_pages(total, page_size),
        },
    )


@router.post("/notifications/{log_id}/retry", name="admin_notification_retry")
async def admin_notification_retry(
    log_id: int,
    session: AsyncSession = Depends(get_session),
    _admin: User = Depends(get_current_admin),
):
    from app.notifications.dispatcher import get_notifier

    log_entry = await session.scalar(
        select(NotificationLog).where(NotificationLog.id == log_id)
    )
    if not log_entry:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Log not found")
    if not log_entry.digest_id or not log_entry.channel_id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Cannot retry this entry")

    digest = await session.get(Digest, log_entry.digest_id)
    user = await session.get(User, log_entry.user_id)
    channel = await session.get(NotificationChannel, log_entry.channel_id)
    if not digest or not user or not channel:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Missing related records")

    notifier = get_notifier(channel.channel_type)
    if not notifier:
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            f"No notifier for type: {channel.channel_type}")

    config = _parse_json(channel.config)
    result = await notifier.send(config, digest, user)
    log_entry.retry_count += 1
    if result.success:
        log_entry.status = "sent"
        log_entry.error_message = None
        log_entry.sent_at = datetime.now(timezone.utc)
    else:
        log_entry.status = "failed"
        log_entry.error_message = result.error
    await session.commit()
    return _redirect("/admin/notifications")


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------

@router.get("/settings", name="admin_settings")
async def admin_settings(
    request: Request,
    admin: User = Depends(get_current_admin),
):
    scheduler = getattr(request.app.state, "scheduler", None)
    aggregator = getattr(request.app.state, "aggregator", None)

    jobs: list[dict[str, Any]] = []
    if scheduler is not None:
        for job in scheduler.get_jobs():
            jobs.append({
                "id": job.id,
                "next_run_time": job.next_run_time,
                "trigger": str(job.trigger),
            })

    source_total = len(getattr(aggregator, "sources", []) or build_sources())
    config_view = {
        "poll_interval_seconds": settings.poll_interval_seconds,
        "default_page_size": settings.default_page_size,
        "max_page_size": settings.max_page_size,
        "rate_limit_per_host": settings.rate_limit_per_host,
        "access_token_expire_minutes": settings.access_token_expire_minutes,
        "refresh_token_expire_days": settings.refresh_token_expire_days,
        "openai_match_model": settings.openai_match_model,
        "openai_digest_model": settings.openai_digest_model,
    }

    return _templates(request).TemplateResponse(
        "admin/settings.html",
        {
            "request": request,
            "current_user": admin,
            "scheduler_running": bool(getattr(scheduler, "running", False)),
            "jobs": jobs,
            "source_total": source_total,
            "config": config_view,
        },
    )


@router.post("/settings/refresh-all", name="admin_refresh_all")
async def admin_refresh_all(
    request: Request,
    _admin: User = Depends(get_current_admin),
):
    aggregator = getattr(request.app.state, "aggregator", None)
    if aggregator is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Aggregator unavailable")
    await aggregator.refresh_all()
    return _redirect("/admin/settings")


@router.post("/settings/scheduler/pause", name="admin_scheduler_pause")
async def admin_scheduler_pause(
    request: Request,
    _admin: User = Depends(get_current_admin),
):
    scheduler = getattr(request.app.state, "scheduler", None)
    if scheduler is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Scheduler unavailable")
    scheduler.pause()
    return _redirect("/admin/settings")


@router.post("/settings/scheduler/resume", name="admin_scheduler_resume")
async def admin_scheduler_resume(
    request: Request,
    _admin: User = Depends(get_current_admin),
):
    scheduler = getattr(request.app.state, "scheduler", None)
    if scheduler is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Scheduler unavailable")
    scheduler.resume()
    return _redirect("/admin/settings")


# ---------------------------------------------------------------------------
# Source Registry (Free vs Premium Sources Management)
# ---------------------------------------------------------------------------

@router.get("/source-registry", name="admin_source_registry")
async def admin_source_registry(
    request: Request,
    lang: str = Query(default="en"),
    admin: User = Depends(get_current_admin),
    session: AsyncSession = Depends(get_session),
):
    """Source registry management page with i18n support."""
    from app.models import SourceRegistry
    
    # Load translations
    import json
    from pathlib import Path
    
    i18n_path = Path(__file__).parent.parent / "i18n" / f"{lang}.json"
    translations = {}
    if i18n_path.exists():
        with open(i18n_path, 'r', encoding='utf-8') as f:
            translations = json.load(f)
    
    # Get all sources
    all_sources = (await session.execute(
        select(SourceRegistry).order_by(
            SourceRegistry.is_premium.desc(),
            SourceRegistry.tier.asc(),
            SourceRegistry.name.asc()
        )
    )).scalars().all()
    
    free_sources = [s for s in all_sources if not s.is_premium]
    premium_sources = [s for s in all_sources if s.is_premium]
    
    # Get stats
    total = len(all_sources)
    free_count = len(free_sources)
    premium_count = len(premium_sources)
    enabled_count = sum(1 for s in all_sources if s.is_enabled)
    
    # Get unique platforms
    platforms = sorted(set(s.platform for s in all_sources))
    
    stats = {
        "total": total,
        "free": free_count,
        "premium": premium_count,
        "enabled": enabled_count,
        "disabled": total - enabled_count,
    }
    
    return _templates(request).TemplateResponse(
        "admin/source_registry.html",
        {
            "request": request,
            "current_user": admin,
            "free_sources": free_sources,
            "premium_sources": premium_sources,
            "stats": stats,
            "platforms": platforms,
            "lang": lang,
            "t": translations,
        },
    )
