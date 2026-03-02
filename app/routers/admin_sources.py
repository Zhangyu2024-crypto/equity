from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import func, select

from app.auth import get_current_admin
from app.database import AsyncSessionLocal
from app.models import SourceRegistry, User
from app.sources.registry import discover_source_classes

router = APIRouter(prefix="/api/admin/sources", tags=["admin-sources"])


class SourceRegistryUpdate(BaseModel):
    is_enabled: Optional[bool] = None
    display_name_zh: Optional[str] = None
    description_zh: Optional[str] = None


@router.get("/list")
async def list_sources(
    platform: Optional[str] = Query(default=None),
    tier: Optional[int] = Query(default=None),
    is_premium: Optional[bool] = Query(default=None),
    is_enabled: Optional[bool] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(get_current_admin),
):
    """List all registered sources with filtering."""
    async with AsyncSessionLocal() as session:
        # Build query
        query = select(SourceRegistry)

        if platform:
            query = query.where(SourceRegistry.platform == platform)
        if tier is not None:
            query = query.where(SourceRegistry.tier == tier)
        if is_premium is not None:
            query = query.where(SourceRegistry.is_premium == is_premium)
        if is_enabled is not None:
            query = query.where(SourceRegistry.is_enabled == is_enabled)

        # Count total
        count_query = select(func.count()).select_from(query.subquery())
        total = (await session.execute(count_query)).scalar() or 0

        # Paginate
        query = query.order_by(
            SourceRegistry.is_premium.desc(),
            SourceRegistry.tier.asc(),
            SourceRegistry.name.asc(),
        ).offset((page - 1) * page_size).limit(page_size)

        results = (await session.execute(query)).scalars().all()

        return {
            "items": [r.to_dict() for r in results],
            "page": page,
            "page_size": page_size,
            "total": total,
        }


@router.get("/stats")
async def get_source_stats(
    current_user: User = Depends(get_current_admin),
):
    """Get source statistics."""
    async with AsyncSessionLocal() as session:
        # Total sources
        total = (await session.execute(
            select(func.count()).select_from(SourceRegistry)
        )).scalar() or 0

        # By platform
        by_platform = (await session.execute(
            select(
                SourceRegistry.platform,
                func.count(SourceRegistry.id),
            ).group_by(SourceRegistry.platform)
        )).all()

        # By tier
        by_tier = (await session.execute(
            select(
                SourceRegistry.tier,
                func.count(SourceRegistry.id),
            ).group_by(SourceRegistry.tier)
        )).all()

        # Premium vs Free
        premium_count = (await session.execute(
            select(func.count()).select_from(SourceRegistry).where(
                SourceRegistry.is_premium == True
            )
        )).scalar() or 0

        free_count = total - premium_count

        # Enabled vs Disabled
        enabled_count = (await session.execute(
            select(func.count()).select_from(SourceRegistry).where(
                SourceRegistry.is_enabled == True
            )
        )).scalar() or 0

        return {
            "total": total,
            "free": free_count,
            "premium": premium_count,
            "enabled": enabled_count,
            "disabled": total - enabled_count,
            "by_platform": {p: c for p, c in by_platform},
            "by_tier": {t: c for t, c in by_tier},
        }


@router.post("/sync")
async def sync_sources(
    current_user: User = Depends(get_current_admin),
):
    """Sync source registry with discovered sources."""
    discovered = discover_source_classes()

    async with AsyncSessionLocal() as session:
        synced = 0
        for cls in discovered:
            inst = cls()

            # Check if exists
            existing = (await session.execute(
                select(SourceRegistry).where(SourceRegistry.name == inst.name)
            )).scalar_one_or_none()

            if existing:
                # Update metadata
                existing.platform = getattr(inst, 'platform', 'rss')
                existing.category = inst.category
                existing.tier = getattr(inst, 'tier', 3)
                synced += 1
            else:
                # Create new
                is_premium = getattr(inst, 'IS_PREMIUM', False)
                requires_auth = getattr(inst, 'REQUIRES_AUTH', False)
                cost_level = getattr(inst, 'COST_LEVEL', 'free' if not is_premium else None)
                cost_info = getattr(inst, 'COST_INFO', None)

                new_source = SourceRegistry(
                    name=inst.name,
                    display_name=getattr(inst, 'display_name', inst.name),
                    platform=getattr(inst, 'platform', 'rss'),
                    category=inst.category,
                    tier=getattr(inst, 'tier', 3),
                    is_premium=is_premium,
                    is_enabled=not is_premium,  # Premium sources disabled by default
                    requires_auth=requires_auth,
                    cost_level=cost_level,
                    cost_info=cost_info,
                )
                session.add(new_source)
                synced += 1

        await session.commit()

    return {
        "synced": synced,
        "total_discovered": len(discovered),
    }


@router.patch("/{source_id}")
async def update_source(
    source_id: int,
    update: SourceRegistryUpdate,
    current_user: User = Depends(get_current_admin),
):
    """Update source configuration."""
    async with AsyncSessionLocal() as session:
        source = await session.get(SourceRegistry, source_id)
        if not source:
            raise HTTPException(status_code=404, detail="Source not found")

        if update.is_enabled is not None:
            source.is_enabled = update.is_enabled
        if update.display_name_zh is not None:
            source.display_name_zh = update.display_name_zh
        if update.description_zh is not None:
            source.description_zh = update.description_zh

        await session.commit()
        await session.refresh(source)

        return source.to_dict()


@router.post("/{source_id}/enable")
async def enable_source(
    source_id: int,
    current_user: User = Depends(get_current_admin),
):
    """Enable a source."""
    async with AsyncSessionLocal() as session:
        source = await session.get(SourceRegistry, source_id)
        if not source:
            raise HTTPException(status_code=404, detail="Source not found")

        source.is_enabled = True
        await session.commit()

        return {"success": True, "source": source.name, "is_enabled": True}


@router.post("/{source_id}/disable")
async def disable_source(
    source_id: int,
    current_user: User = Depends(get_current_admin),
):
    """Disable a source."""
    async with AsyncSessionLocal() as session:
        source = await session.get(SourceRegistry, source_id)
        if not source:
            raise HTTPException(status_code=404, detail="Source not found")

        source.is_enabled = False
        await session.commit()

        return {"success": True, "source": source.name, "is_enabled": False}
