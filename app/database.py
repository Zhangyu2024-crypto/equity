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
    if "articles" not in tables:
        return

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

    # Normalize any existing data to lowercase canonical form.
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


async def init_db() -> None:
    """Create all tables if they don't already exist."""
    from .models import Base

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(_migrate_locale_columns)
