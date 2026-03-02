from __future__ import annotations

import re
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import (
    create_access_token,
    create_refresh_token,
    decode_token,
    get_current_user,
    hash_password,
    verify_password,
    _extract_bearer,
)
from app.config import settings
from app.database import get_session
from app.models import User

router = APIRouter(prefix="/api/auth", tags=["auth"])
limiter = Limiter(key_func=get_remote_address)

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_USERNAME_RE = re.compile(r"^[a-zA-Z0-9_-]{3,64}$")


# ---------------------------------------------------------------------------
# Request / response schemas
# ---------------------------------------------------------------------------

class RegisterRequest(BaseModel):
    email: str
    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: str
    password: str = Field(min_length=1, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: Optional[str] = None


class UpdateProfileRequest(BaseModel):
    username: Optional[str] = Field(default=None, min_length=3, max_length=64)
    timezone: Optional[str] = Field(default=None, max_length=64)
    language: Optional[str] = Field(default=None, max_length=8)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _normalize_email(email: str) -> str:
    return email.strip().lower()


def _serialize_user(user: User) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "username": user.username,
        "is_active": user.is_active,
        "timezone": user.timezone,
        "language": user.language,
        "created_at": user.created_at.isoformat() if user.created_at else None,
        "updated_at": user.updated_at.isoformat() if user.updated_at else None,
    }


def _build_auth_response(user: User) -> dict:
    access_token = create_access_token(user.id)
    refresh_token = create_refresh_token(user.id)
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "user": _serialize_user(user),
    }


def _set_auth_cookies(response: Response, access_token: str, refresh_token: str) -> None:
    response.set_cookie(
        key="access_token",
        value=f"Bearer {access_token}",
        httponly=True,
        samesite="lax",
        max_age=settings.access_token_expire_minutes * 60,
        path="/",
    )
    response.set_cookie(
        key="refresh_token",
        value=f"Bearer {refresh_token}",
        httponly=True,
        samesite="lax",
        max_age=settings.refresh_token_expire_days * 86400,
        path="/",
    )


def _clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(key="access_token", path="/")
    response.delete_cookie(key="refresh_token", path="/")


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@router.post("/register", status_code=status.HTTP_201_CREATED)
@limiter.limit("5/hour")
async def register(
    request: Request,
    payload: RegisterRequest,
    response: Response,
    session: AsyncSession = Depends(get_session),
):
    email = _normalize_email(payload.email)
    if not _EMAIL_RE.match(email):
        raise HTTPException(status_code=422, detail="Invalid email format")
    if not _USERNAME_RE.match(payload.username):
        raise HTTPException(status_code=422, detail="Username must be 3-64 chars (letters, digits, _ -)")

    existing = await session.scalar(
        select(User).where(
            (func.lower(User.email) == email) | (func.lower(User.username) == payload.username.lower())
        )
    )
    if existing:
        if existing.email.lower() == email:
            raise HTTPException(status_code=409, detail="Email already registered")
        raise HTTPException(status_code=409, detail="Username already taken")

    user = User(
        email=email,
        username=payload.username.strip(),
        hashed_password=hash_password(payload.password),
    )
    session.add(user)
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(status_code=409, detail="Email or username already registered")

    await session.refresh(user)
    auth_data = _build_auth_response(user)
    _set_auth_cookies(response, auth_data["access_token"], auth_data["refresh_token"])
    return auth_data


@router.post("/login")
@limiter.limit("10/hour")
async def login(
    request: Request,
    payload: LoginRequest,
    response: Response,
    session: AsyncSession = Depends(get_session),
):
    email = _normalize_email(payload.email)
    user = await session.scalar(select(User).where(func.lower(User.email) == email))
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is disabled")

    auth_data = _build_auth_response(user)
    _set_auth_cookies(response, auth_data["access_token"], auth_data["refresh_token"])
    return auth_data


@router.post("/refresh")
async def refresh_tokens(
    request: Request,
    response: Response,
    payload: Optional[RefreshRequest] = None,
    session: AsyncSession = Depends(get_session),
):
    token: Optional[str] = None
    if payload and payload.refresh_token:
        token = _extract_bearer(payload.refresh_token)
    if not token:
        token = _extract_bearer(request.cookies.get("refresh_token"))
    if not token:
        raise HTTPException(status_code=401, detail="Missing refresh token")

    claims = decode_token(token, expected_type="refresh")
    try:
        user_id = int(claims["sub"])
    except (KeyError, TypeError, ValueError):
        raise HTTPException(status_code=401, detail="Invalid refresh token")

    user = await session.scalar(
        select(User).where(User.id == user_id, User.is_active.is_(True))
    )
    if not user:
        raise HTTPException(status_code=401, detail="User not found or inactive")

    auth_data = _build_auth_response(user)
    _set_auth_cookies(response, auth_data["access_token"], auth_data["refresh_token"])
    return auth_data


@router.post("/logout")
async def logout(response: Response):
    _clear_auth_cookies(response)
    return {"detail": "Logged out"}


@router.get("/me")
async def get_me(current_user: User = Depends(get_current_user)):
    return _serialize_user(current_user)


@router.patch("/me")
async def update_me(
    payload: UpdateProfileRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    if payload.username is not None:
        if not _USERNAME_RE.match(payload.username):
            raise HTTPException(status_code=422, detail="Invalid username format")
        if payload.username.lower() != current_user.username.lower():
            conflict = await session.scalar(
                select(User.id).where(
                    func.lower(User.username) == payload.username.lower(),
                    User.id != current_user.id,
                )
            )
            if conflict:
                raise HTTPException(status_code=409, detail="Username already taken")
            current_user.username = payload.username.strip()

    if payload.timezone is not None:
        current_user.timezone = payload.timezone.strip()
    if payload.language is not None:
        current_user.language = payload.language.strip().lower()

    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(status_code=409, detail="Username already taken")
    await session.refresh(current_user)
    return _serialize_user(current_user)


@router.put("/me/password")
async def change_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    if not verify_password(payload.current_password, current_user.hashed_password):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    if payload.current_password == payload.new_password:
        raise HTTPException(status_code=400, detail="New password must be different")

    current_user.hashed_password = hash_password(payload.new_password)
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(status_code=500, detail="Failed to update password")
    return {"detail": "Password updated"}
