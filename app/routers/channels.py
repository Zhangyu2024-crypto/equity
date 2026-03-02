from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user
from app.database import get_session
from app.models import NotificationChannel, User

router = APIRouter(prefix="/api/channels", tags=["channels"])

ALLOWED_TYPES = {"email", "webhook", "telegram", "wechat"}


def _iso(dt: Optional[datetime]) -> Optional[str]:
    return dt.isoformat() if dt else None


def _serialize_channel(ch: NotificationChannel) -> dict[str, Any]:
    config = {}
    if ch.config:
        try:
            config = json.loads(ch.config)
        except json.JSONDecodeError:
            pass
    # Mask sensitive fields
    safe_config: dict[str, Any] = {}
    for k, v in config.items():
        if k in ("secret", "password", "token") and isinstance(v, str) and len(v) > 4:
            safe_config[k] = v[:4] + "****"
        else:
            safe_config[k] = v

    return {
        "id": ch.id,
        "user_id": ch.user_id,
        "channel_type": ch.channel_type,
        "config": safe_config,
        "is_active": ch.is_active,
        "is_verified": ch.is_verified,
        "created_at": _iso(ch.created_at),
    }


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class ChannelCreate(BaseModel):
    channel_type: str = Field(min_length=1, max_length=32)
    config: dict[str, Any] = Field(default_factory=dict)
    is_active: bool = True


class ChannelUpdate(BaseModel):
    config: Optional[dict[str, Any]] = None
    is_active: Optional[bool] = None


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@router.get("")
async def list_channels(
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    rows = (
        await session.scalars(
            select(NotificationChannel)
            .where(NotificationChannel.user_id == current_user.id)
            .order_by(desc(NotificationChannel.created_at))
        )
    ).all()
    return {"items": [_serialize_channel(ch) for ch in rows], "total": len(rows)}


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_channel(
    payload: ChannelCreate,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    ctype = payload.channel_type.strip().lower()
    if ctype not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported channel type. Allowed: {', '.join(sorted(ALLOWED_TYPES))}",
        )

    ch = NotificationChannel(
        user_id=current_user.id,
        channel_type=ctype,
        config=json.dumps(payload.config, ensure_ascii=False) if payload.config else None,
        is_active=payload.is_active,
    )
    session.add(ch)
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(status_code=409, detail="Channel of this type already exists")
    await session.refresh(ch)
    return _serialize_channel(ch)


@router.patch("/{channel_id}")
async def update_channel(
    channel_id: int,
    payload: ChannelUpdate,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    ch = await session.scalar(
        select(NotificationChannel).where(
            NotificationChannel.id == channel_id,
            NotificationChannel.user_id == current_user.id,
        )
    )
    if not ch:
        raise HTTPException(status_code=404, detail="Channel not found")

    if payload.config is not None:
        ch.config = json.dumps(payload.config, ensure_ascii=False)
    if payload.is_active is not None:
        ch.is_active = payload.is_active

    await session.commit()
    await session.refresh(ch)
    return _serialize_channel(ch)


@router.delete("/{channel_id}")
async def delete_channel(
    channel_id: int,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    ch = await session.scalar(
        select(NotificationChannel).where(
            NotificationChannel.id == channel_id,
            NotificationChannel.user_id == current_user.id,
        )
    )
    if not ch:
        raise HTTPException(status_code=404, detail="Channel not found")

    await session.delete(ch)
    await session.commit()
    return {"detail": "Channel deleted"}


@router.post("/{channel_id}/test")
async def test_channel(
    channel_id: int,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    ch = await session.scalar(
        select(NotificationChannel).where(
            NotificationChannel.id == channel_id,
            NotificationChannel.user_id == current_user.id,
        )
    )
    if not ch:
        raise HTTPException(status_code=404, detail="Channel not found")

    from app.notifications.dispatcher import get_notifier

    notifier = get_notifier(ch.channel_type)
    if not notifier:
        raise HTTPException(status_code=400, detail=f"No notifier for type: {ch.channel_type}")

    config: dict[str, Any] = {}
    if ch.config:
        try:
            config = json.loads(ch.config)
        except json.JSONDecodeError:
            pass

    verified = await notifier.verify(config)
    if verified and not ch.is_verified:
        ch.is_verified = True
        await session.commit()

    return {
        "channel_id": ch.id,
        "channel_type": ch.channel_type,
        "verified": verified,
    }
