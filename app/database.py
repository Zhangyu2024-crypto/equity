from __future__ import annotations

import logging
from collections.abc import AsyncIterator

from sqlalchemy import event
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from .config import settings

logger = logging.getLogger(__name__)

# Ensure the database directory exists before engine creation.
settings.db_path.parent.mkdir(parents=True, exist_ok=True)

engine = create_async_engine(
    settings.database_url,
    echo=False,
    pool_pre_ping=True,
)


@event.listens_for(engine.sync_engine, "connect")
def _set_sqlite_pragmas(dbapi_connection, _connection_record):
    """Apply WAL mode and performance pragmas on every new connection."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode = WAL")
    cursor.execute("PRAGMA synchronous = NORMAL")
    cursor.execute("PRAGMA foreign_keys = ON")
    cursor.execute("PRAGMA busy_timeout = 5000")
    cursor.close()


AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    autoflush=False,
    expire_on_commit=False,
)


async def get_session() -> AsyncIterator[AsyncSession]:
    """FastAPI dependency that yields an async database session."""
    async with AsyncSessionLocal() as session:
        yield session


def _migrate_locale_columns(sync_conn) -> None:
    """Add country/language columns and indexes for existing SQLite databases."""
    if sync_conn.dialect.name != "sqlite":
        return

    tables = {
        str(row[0])
        for row in sync_conn.exec_driver_sql(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
    }
    # --- articles table migrations ---
    if "articles" in tables:
        existing = {
            str(row[1])
            for row in sync_conn.exec_driver_sql("PRAGMA table_info('articles')").fetchall()
        }

        if "country" not in existing:
            sync_conn.exec_driver_sql(
                "ALTER TABLE articles ADD COLUMN country VARCHAR(8) NOT NULL DEFAULT 'us'"
            )
            logger.info("Migration: added articles.country column")

        if "language" not in existing:
            sync_conn.exec_driver_sql(
                "ALTER TABLE articles ADD COLUMN language VARCHAR(8) NOT NULL DEFAULT 'en'"
            )
            logger.info("Migration: added articles.language column")

        if "ai_summary" not in existing:
            sync_conn.exec_driver_sql("ALTER TABLE articles ADD COLUMN ai_summary TEXT")
            logger.info("Migration: added articles.ai_summary column")

        if "platform" not in existing:
            sync_conn.exec_driver_sql(
                "ALTER TABLE articles ADD COLUMN platform VARCHAR(16) NOT NULL DEFAULT 'rss'"
            )
            logger.info("Migration: added articles.platform column")

        if "platform_item_id" not in existing:
            sync_conn.exec_driver_sql(
                "ALTER TABLE articles ADD COLUMN platform_item_id VARCHAR(256)"
            )
            logger.info("Migration: added articles.platform_item_id column")

        if "content_text" not in existing:
            sync_conn.exec_driver_sql("ALTER TABLE articles ADD COLUMN content_text TEXT")
            logger.info("Migration: added articles.content_text column")

        if "author_id" not in existing:
            sync_conn.exec_driver_sql("ALTER TABLE articles ADD COLUMN author_id VARCHAR(128)")
            logger.info("Migration: added articles.author_id column")

        if "author_name" not in existing:
            sync_conn.exec_driver_sql("ALTER TABLE articles ADD COLUMN author_name VARCHAR(128)")
            logger.info("Migration: added articles.author_name column")

        if "author_handle" not in existing:
            sync_conn.exec_driver_sql("ALTER TABLE articles ADD COLUMN author_handle VARCHAR(128)")
            logger.info("Migration: added articles.author_handle column")

        if "engagement_json" not in existing:
            sync_conn.exec_driver_sql("ALTER TABLE articles ADD COLUMN engagement_json TEXT")
            logger.info("Migration: added articles.engagement_json column")

        if "media_json" not in existing:
            sync_conn.exec_driver_sql("ALTER TABLE articles ADD COLUMN media_json TEXT")
            logger.info("Migration: added articles.media_json column")

        if "parent_item_id" not in existing:
            sync_conn.exec_driver_sql("ALTER TABLE articles ADD COLUMN parent_item_id VARCHAR(256)")
            logger.info("Migration: added articles.parent_item_id column")

        if "is_deleted" not in existing:
            sync_conn.exec_driver_sql(
                "ALTER TABLE articles ADD COLUMN is_deleted BOOLEAN NOT NULL DEFAULT 0"
            )
            logger.info("Migration: added articles.is_deleted column")

        if "is_edited" not in existing:
            sync_conn.exec_driver_sql(
                "ALTER TABLE articles ADD COLUMN is_edited BOOLEAN NOT NULL DEFAULT 0"
            )
            logger.info("Migration: added articles.is_edited column")

        sync_conn.exec_driver_sql(
            "UPDATE articles SET country = lower(trim(country)) "
            "WHERE country != lower(trim(country))"
        )
        sync_conn.exec_driver_sql(
            "UPDATE articles SET language = lower(replace(trim(language), '_', '-')) "
            "WHERE language != lower(replace(trim(language), '_', '-'))"
        )

        sync_conn.exec_driver_sql(
            "CREATE INDEX IF NOT EXISTS ix_articles_country ON articles (country)"
        )
        sync_conn.exec_driver_sql(
            "CREATE INDEX IF NOT EXISTS ix_articles_language ON articles (language)"
        )
        sync_conn.exec_driver_sql(
            "CREATE INDEX IF NOT EXISTS ix_articles_country_agency ON articles (country, agency)"
        )
        sync_conn.exec_driver_sql(
            "CREATE INDEX IF NOT EXISTS ix_articles_platform ON articles (platform)"
        )
        sync_conn.exec_driver_sql(
            "CREATE INDEX IF NOT EXISTS ix_articles_platform_item_id ON articles (platform_item_id)"
        )
        sync_conn.exec_driver_sql(
            "CREATE INDEX IF NOT EXISTS ix_articles_author_handle ON articles (author_handle)"
        )

    # --- source_registry table migrations ---
    if "source_registry" in tables:
        registry_cols = {
            str(row[1])
            for row in sync_conn.exec_driver_sql("PRAGMA table_info('source_registry')").fetchall()
        }
        # Add any missing columns here if needed in future migrations

    # --- users table migrations ---
    if "users" in tables:
        user_cols = {
            str(row[1])
            for row in sync_conn.exec_driver_sql("PRAGMA table_info('users')").fetchall()
        }
        if "is_admin" not in user_cols:
            sync_conn.exec_driver_sql(
                "ALTER TABLE users ADD COLUMN is_admin BOOLEAN NOT NULL DEFAULT 0"
            )
            logger.info("Migration: added users.is_admin column")
        sync_conn.exec_driver_sql(
            "CREATE INDEX IF NOT EXISTS ix_users_is_admin ON users (is_admin)"
        )

    # --- digests table migrations ---
    if "digests" in tables:
        digest_cols = {
            str(row[1])
            for row in sync_conn.exec_driver_sql("PRAGMA table_info('digests')").fetchall()
        }
        if "smart_subscription_id" not in digest_cols:
            sync_conn.exec_driver_sql(
                "ALTER TABLE digests ADD COLUMN smart_subscription_id INTEGER"
            )
            logger.info("Migration: added digests.smart_subscription_id column")
        sync_conn.exec_driver_sql(
            "CREATE INDEX IF NOT EXISTS ix_digests_smart_subscription_id "
            "ON digests (smart_subscription_id)"
        )

    # --- topic_analyses table migrations ---
    if "topic_analyses" in tables:
        ta_cols = {
            str(row[1])
            for row in sync_conn.exec_driver_sql(
                "PRAGMA table_info('topic_analyses')"
            ).fetchall()
        }
        if "analysis_result" not in ta_cols:
            sync_conn.exec_driver_sql(
                "ALTER TABLE topic_analyses ADD COLUMN analysis_result TEXT"
            )
            logger.info("Migration: added topic_analyses.analysis_result column")

    # --- smart_subscriptions table migrations ---
    if "smart_subscriptions" in tables:
        ss_cols = {
            str(row[1])
            for row in sync_conn.exec_driver_sql(
                "PRAGMA table_info('smart_subscriptions')"
            ).fetchall()
        }
        if "assessment_history" not in ss_cols:
            sync_conn.exec_driver_sql(
                "ALTER TABLE smart_subscriptions ADD COLUMN assessment_history TEXT"
            )
            logger.info("Migration: added smart_subscriptions.assessment_history column")


async def _seed_admin(session: AsyncSession) -> None:
    """Create default admin user if not exists; ensure admin flag is set."""
    from .models import User

    existing = (await session.execute(
        __import__("sqlalchemy").select(User).where(User.username == "admin")
    )).scalar_one_or_none()
    if existing:
        if not existing.is_admin:
            existing.is_admin = True
            await session.commit()
            logger.info("Updated existing admin user with is_admin=True")
        return

    from .auth import hash_password

    admin = User(
        email="admin@localhost",
        username="admin",
        hashed_password=hash_password("admin123456"),
        is_active=True,
        is_admin=True,
        timezone="UTC",
        language="zh",
    )
    session.add(admin)
    await session.commit()
    logger.info("Seeded admin user (admin / admin123456)")


async def init_db() -> None:
    """Create all tables if they don't already exist."""
    from .models import Base

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(_migrate_locale_columns)

    # Seed admin user
    async with AsyncSessionLocal() as session:
        await _seed_admin(session)
