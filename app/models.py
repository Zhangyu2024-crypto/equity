from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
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
    __table_args__ = (
        UniqueConstraint("platform", "platform_item_id", name="uq_platform_item"),
    )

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
    platform: Mapped[str] = mapped_column(
        String(16), nullable=False, index=True, default="rss", server_default="rss",
    )
    platform_item_id: Mapped[Optional[str]] = mapped_column(
        String(256), nullable=True, index=True,
    )
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    url: Mapped[str] = mapped_column(
        String(1024), nullable=False, unique=True, index=True,
    )
    summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    content_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    author_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    author_name: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    author_handle: Mapped[Optional[str]] = mapped_column(
        String(128), nullable=True, index=True,
    )
    engagement_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    media_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    parent_item_id: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    is_deleted: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="0",
    )
    is_edited: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="0",
    )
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
            "platform": self.platform,
            "platform_item_id": self.platform_item_id,
            "title": self.title,
            "url": self.url,
            "summary": self.summary,
            "content_text": self.content_text,
            "author_id": self.author_id,
            "author_name": self.author_name,
            "author_handle": self.author_handle,
            "engagement_json": self.engagement_json,
            "media_json": self.media_json,
            "parent_item_id": self.parent_item_id,
            "is_deleted": self.is_deleted,
            "is_edited": self.is_edited,
            "ai_summary": self.ai_summary,
            "published_at": self.published_at.isoformat() if self.published_at else None,
            "fetched_at": self.fetched_at.isoformat() if self.fetched_at else None,
            "content_hash": self.content_hash,
        }


class SourceState(Base):
    """Persists cursor / checkpoint data for social-media source adapters."""

    __tablename__ = "source_state"

    source_name: Mapped[str] = mapped_column(String(128), primary_key=True)
    cursor_data: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class SourceRegistry(Base):
    """Registry of all available information sources with metadata."""

    __tablename__ = "source_registry"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False, unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(256), nullable=False)
    display_name_zh: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    platform: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)

    # Source classification
    tier: Mapped[int] = mapped_column(Integer, nullable=False, default=3, index=True)
    is_premium: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="0", index=True,
    )
    is_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="1", index=True,
    )

    # Premium source info
    requires_auth: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="0",
    )
    cost_level: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    # free | low ($0-50/mo) | medium ($50-500/mo) | high ($500+/mo)
    cost_info: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    auth_config_template: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Metadata
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    description_zh: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    homepage_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    api_docs_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)

    # Stats
    article_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0",
    )
    last_fetch_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True,
    )
    last_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(),
        onupdate=func.now(),
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "display_name": self.display_name,
            "display_name_zh": self.display_name_zh,
            "platform": self.platform,
            "category": self.category,
            "tier": self.tier,
            "is_premium": self.is_premium,
            "is_enabled": self.is_enabled,
            "requires_auth": self.requires_auth,
            "cost_level": self.cost_level,
            "cost_info": self.cost_info,
            "description": self.description,
            "description_zh": self.description_zh,
            "homepage_url": self.homepage_url,
            "api_docs_url": self.api_docs_url,
            "article_count": self.article_count,
            "last_fetch_at": self.last_fetch_at.isoformat() if self.last_fetch_at else None,
            "last_error": self.last_error,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }


# ---------------------------------------------------------------------------
# Custom Sources (user-defined RSS feeds)
# ---------------------------------------------------------------------------

class CustomSource(Base):
    """Persisted user-defined RSS source configuration."""

    __tablename__ = "custom_sources"
    __table_args__ = (
        CheckConstraint("tier IN (1, 2, 3)", name="ck_custom_sources_tier"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True, index=True,
    )
    display_name: Mapped[str] = mapped_column(String(128), nullable=False)
    country: Mapped[str] = mapped_column(
        String(8), nullable=False, index=True, default="us", server_default="us",
    )
    language: Mapped[str] = mapped_column(
        String(16), nullable=False, index=True, default="en", server_default="en",
    )
    category: Mapped[str] = mapped_column(
        String(64), nullable=False, index=True, default="general", server_default="general",
    )
    tier: Mapped[int] = mapped_column(
        Integer, nullable=False, index=True, default=3, server_default="3",
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, index=True, default=True, server_default="1",
    )
    feed_config: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(),
        onupdate=func.now(),
    )

    def feed_tuples(self) -> List[tuple[str, str]]:
        """Parse feed_config JSON into ``(url, category)`` pairs.

        Delegates to the canonical deserializer in ``_custom_runtime``.
        """
        from app.sources.news._custom_runtime import deserialize_feeds

        return deserialize_feeds(self.feed_config)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "display_name": self.display_name,
            "country": self.country,
            "language": self.language,
            "category": self.category,
            "tier": self.tier,
            "is_active": self.is_active,
            "feeds": [{"url": u, "category": c} for u, c in self.feed_tuples()],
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
    is_admin: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="0", index=True,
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
    smart_subscriptions: Mapped[List["SmartSubscription"]] = relationship(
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
    smart_subscription_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("smart_subscriptions.id", ondelete="SET NULL"), nullable=True, index=True,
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
    smart_subscription: Mapped[Optional["SmartSubscription"]] = relationship(
        back_populates="digests",
    )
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


# ---------------------------------------------------------------------------
# Smart Subscription (LLM-driven topic monitoring)
# ---------------------------------------------------------------------------

class SmartSubscription(Base):
    __tablename__ = "smart_subscriptions"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True,
    )
    name: Mapped[str] = mapped_column(String(128), nullable=False)

    # User input
    user_query: Mapped[str] = mapped_column(Text, nullable=False)
    user_context: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # LLM-generated strategy
    analysis_strategy: Mapped[str] = mapped_column(Text, nullable=False)
    source_weights: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    strategy_history: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    assessment_history: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Control
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="1",
    )
    auto_adjust: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="1",
    )
    notification_threshold: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.7, server_default="0.7",
    )
    max_articles_per_digest: Mapped[int] = mapped_column(
        Integer, nullable=False, default=20, server_default="20",
    )
    digest_schedule: Mapped[str] = mapped_column(
        String(32), nullable=False, default="daily", server_default="daily",
    )

    # Timestamps
    last_strategy_update: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True,
    )
    last_analysis_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True,
    )
    last_processed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(),
        onupdate=func.now(),
    )

    # Relationships
    user: Mapped["User"] = relationship(back_populates="smart_subscriptions")
    matched_articles: Mapped[List["SmartMatchedArticle"]] = relationship(
        back_populates="smart_subscription", cascade="all, delete-orphan",
    )
    topic_analyses: Mapped[List["TopicAnalysis"]] = relationship(
        back_populates="smart_subscription", cascade="all, delete-orphan",
    )
    digests: Mapped[List["Digest"]] = relationship(back_populates="smart_subscription")


class SmartMatchedArticle(Base):
    __tablename__ = "smart_matched_articles"
    __table_args__ = (
        UniqueConstraint(
            "smart_subscription_id", "article_id", name="uq_smart_sub_article",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    smart_subscription_id: Mapped[int] = mapped_column(
        ForeignKey("smart_subscriptions.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    article_id: Mapped[int] = mapped_column(
        ForeignKey("articles.id", ondelete="CASCADE"), nullable=False, index=True,
    )
    relevance_score: Mapped[float] = mapped_column(Float, nullable=False)
    match_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    key_entities: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    sentiment: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    ai_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    matched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(),
    )

    smart_subscription: Mapped["SmartSubscription"] = relationship(
        back_populates="matched_articles",
    )
    article: Mapped["Article"] = relationship()


class TopicAnalysis(Base):
    __tablename__ = "topic_analyses"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    smart_subscription_id: Mapped[int] = mapped_column(
        ForeignKey("smart_subscriptions.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    period_start: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False,
    )
    period_end: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False,
    )
    timeline: Mapped[str] = mapped_column(Text, nullable=False)
    key_events: Mapped[str] = mapped_column(Text, nullable=False)
    trends: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    stance_analysis: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    predictions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    analysis_result: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    article_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(),
    )

    smart_subscription: Mapped["SmartSubscription"] = relationship(
        back_populates="topic_analyses",
    )
