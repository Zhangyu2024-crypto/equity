from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Article(Base):
    __tablename__ = "articles"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    country: Mapped[str] = mapped_column(
        String(8), nullable=False, index=True, default="us", server_default="us",
    )
    language: Mapped[str] = mapped_column(
        String(8), nullable=False, index=True, default="en", server_default="en",
    )
    agency: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    category: Mapped[str] = mapped_column(
        String(64), nullable=False, index=True, default="general",
    )
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    url: Mapped[str] = mapped_column(
        String(1024), nullable=False, unique=True, index=True,
    )
    summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    published_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True,
    )
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), index=True,
    )
    content_hash: Mapped[Optional[str]] = mapped_column(
        String(64), nullable=True, index=True,
    )
    ai_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    subscription_links: Mapped[List["SubscriptionArticle"]] = relationship(
        back_populates="article", cascade="all, delete-orphan",
    )
    digest_links: Mapped[List["DigestArticle"]] = relationship(
        back_populates="article", cascade="all, delete-orphan",
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "country": self.country,
            "language": self.language,
            "agency": self.agency,
            "category": self.category,
            "title": self.title,
            "url": self.url,
            "summary": self.summary,
            "ai_summary": self.ai_summary,
            "published_at": self.published_at.isoformat() if self.published_at else None,
            "fetched_at": self.fetched_at.isoformat() if self.fetched_at else None,
            "content_hash": self.content_hash,
        }


# ---------------------------------------------------------------------------
# User & Authentication
# ---------------------------------------------------------------------------

class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(320), nullable=False, unique=True, index=True)
    username: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="1",
    )
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="UTC", server_default="UTC")
    language: Mapped[str] = mapped_column(String(8), nullable=False, default="zh", server_default="zh")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now(),
    )

    subscriptions: Mapped[List["Subscription"]] = relationship(
        back_populates="user", cascade="all, delete-orphan",
    )
    digests: Mapped[List["Digest"]] = relationship(
        back_populates="user", cascade="all, delete-orphan",
    )
    notification_channels: Mapped[List["NotificationChannel"]] = relationship(
        back_populates="user", cascade="all, delete-orphan",
    )
    notification_logs: Mapped[List["NotificationLog"]] = relationship(
        back_populates="user", cascade="all, delete-orphan",
    )


# ---------------------------------------------------------------------------
# Subscription (topic monitoring)
# ---------------------------------------------------------------------------

class Subscription(Base):
    __tablename__ = "subscriptions"
    __table_args__ = (
        UniqueConstraint("user_id", "name", name="uq_subscription_user_name"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True,
    )
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    query_keywords: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    query_prompt: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    source_filter: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    category_filter: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    country_filter: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    digest_schedule: Mapped[str] = mapped_column(
        String(32), nullable=False, default="daily", server_default="daily",
    )
    max_articles: Mapped[int] = mapped_column(
        Integer, nullable=False, default=20, server_default="20",
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="1",
    )
    last_processed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now(),
    )

    user: Mapped["User"] = relationship(back_populates="subscriptions")
    matched_articles: Mapped[List["SubscriptionArticle"]] = relationship(
        back_populates="subscription", cascade="all, delete-orphan",
    )
    digests: Mapped[List["Digest"]] = relationship(back_populates="subscription")


class SubscriptionArticle(Base):
    __tablename__ = "subscription_articles"
    __table_args__ = (
        UniqueConstraint("subscription_id", "article_id", name="uq_sub_article"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    subscription_id: Mapped[int] = mapped_column(
        ForeignKey("subscriptions.id", ondelete="CASCADE"), nullable=False, index=True,
    )
    article_id: Mapped[int] = mapped_column(
        ForeignKey("articles.id", ondelete="CASCADE"), nullable=False, index=True,
    )
    relevance_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ai_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    matched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(),
    )

    subscription: Mapped["Subscription"] = relationship(back_populates="matched_articles")
    article: Mapped["Article"] = relationship(back_populates="subscription_links")


# ---------------------------------------------------------------------------
# Digest (AI-generated briefings)
# ---------------------------------------------------------------------------

class Digest(Base):
    __tablename__ = "digests"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True,
    )
    subscription_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("subscriptions.id", ondelete="SET NULL"), nullable=True, index=True,
    )
    title: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    content: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    article_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0",
    )
    period_start: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True,
    )
    period_end: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True,
    )
    generated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True,
    )

    user: Mapped["User"] = relationship(back_populates="digests")
    subscription: Mapped[Optional["Subscription"]] = relationship(back_populates="digests")
    articles: Mapped[List["DigestArticle"]] = relationship(
        back_populates="digest", cascade="all, delete-orphan",
    )
    notification_logs: Mapped[List["NotificationLog"]] = relationship(back_populates="digest")


class DigestArticle(Base):
    __tablename__ = "digest_articles"
    __table_args__ = (
        UniqueConstraint("digest_id", "article_id", name="uq_digest_article"),
    )

    digest_id: Mapped[int] = mapped_column(
        ForeignKey("digests.id", ondelete="CASCADE"), primary_key=True,
    )
    article_id: Mapped[int] = mapped_column(
        ForeignKey("articles.id", ondelete="CASCADE"), primary_key=True,
    )
    display_order: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0",
    )

    digest: Mapped["Digest"] = relationship(back_populates="articles")
    article: Mapped["Article"] = relationship(back_populates="digest_links")


# ---------------------------------------------------------------------------
# Notification channels & logs
# ---------------------------------------------------------------------------

class NotificationChannel(Base):
    __tablename__ = "notification_channels"
    __table_args__ = (
        UniqueConstraint("user_id", "channel_type", name="uq_channel_user_type"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True,
    )
    channel_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    config: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="1",
    )
    is_verified: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="0",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(),
    )

    user: Mapped["User"] = relationship(back_populates="notification_channels")
    logs: Mapped[List["NotificationLog"]] = relationship(back_populates="channel")


class NotificationLog(Base):
    __tablename__ = "notification_logs"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True,
    )
    digest_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("digests.id", ondelete="SET NULL"), nullable=True, index=True,
    )
    channel_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("notification_channels.id", ondelete="SET NULL"), nullable=True, index=True,
    )
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending", server_default="pending", index=True,
    )
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    sent_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True,
    )
    retry_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(),
    )

    user: Mapped["User"] = relationship(back_populates="notification_logs")
    digest: Mapped[Optional["Digest"]] = relationship(back_populates="notification_logs")
    channel: Mapped[Optional["NotificationChannel"]] = relationship(back_populates="logs")
