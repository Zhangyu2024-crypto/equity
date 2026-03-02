from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


def _env(name: str, default: str) -> str:
    return os.getenv(name, default)


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    return int(raw) if raw else default


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    return float(raw) if raw else default


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    # ── Application ──────────────────────────────────────────────
    app_name: str = "Global News Dashboard"
    database_url: str = ""
    db_path: Path = Path("./app/data/aggregator.db")
    user_agent: str = "GlobalNewsDashboard/1.0"

    # ── Scheduler ────────────────────────────────────────────────
    poll_interval_seconds: int = 600          # 10 minutes

    # ── HTTP ─────────────────────────────────────────────────────
    request_timeout: float = 20.0
    connect_timeout: float = 10.0
    rate_limit_per_host: float = 1.0          # max requests/sec per host

    # ── Pagination ───────────────────────────────────────────────
    default_page_size: int = 20
    max_page_size: int = 100

    # ── JWT / Auth ───────────────────────────────────────────────
    jwt_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7

    # ── OpenAI / AI Pipeline ─────────────────────────────────────
    openai_api_key: str = ""
    openai_base_url: Optional[str] = None
    openai_match_model: str = "gpt-4o-mini"
    openai_digest_model: str = "gpt-4o"
    ai_max_concurrent: int = 5
    ai_batch_size: int = 40

    # ── SMTP ─────────────────────────────────────────────────────
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from_email: str = ""
    smtp_from_name: str = "Global News Dashboard"
    smtp_use_tls: bool = True

    # ── Telegram ─────────────────────────────────────────────────
    telegram_bot_token: str = ""

    # ── Social Sources ───────────────────────────────────────────
    telegram_source_bot_token: str = ""
    reddit_client_id: str = ""
    reddit_client_secret: str = ""
    youtube_api_key: str = ""

    # ── Academic Sources ─────────────────────────────────────────
    crossref_mailto: str = ""


def load_settings() -> Settings:
    db_path = Path(_env("DB_PATH", "./app/data/aggregator.db")).expanduser().resolve()
    database_url = _env("DATABASE_URL", f"sqlite+aiosqlite:///{db_path}")

    openai_base_url_raw = os.getenv("OPENAI_BASE_URL", "").strip() or None

    return Settings(
        app_name=_env("APP_NAME", "Global News Dashboard"),
        database_url=database_url,
        db_path=db_path,
        user_agent=_env("USER_AGENT", "GlobalNewsDashboard/1.0"),
        poll_interval_seconds=_env_int("POLL_INTERVAL_SECONDS", 600),
        request_timeout=_env_float("REQUEST_TIMEOUT", 20.0),
        connect_timeout=_env_float("CONNECT_TIMEOUT", 10.0),
        rate_limit_per_host=_env_float("RATE_LIMIT_PER_HOST", 1.0),
        default_page_size=_env_int("DEFAULT_PAGE_SIZE", 20),
        max_page_size=_env_int("MAX_PAGE_SIZE", 100),
        # Auth
        jwt_secret=_env("JWT_SECRET", "change-me-in-production"),
        jwt_algorithm=_env("JWT_ALGORITHM", "HS256"),
        access_token_expire_minutes=_env_int("ACCESS_TOKEN_EXPIRE_MINUTES", 30),
        refresh_token_expire_days=_env_int("REFRESH_TOKEN_EXPIRE_DAYS", 7),
        # AI
        openai_api_key=_env("OPENAI_API_KEY", ""),
        openai_base_url=openai_base_url_raw,
        openai_match_model=_env("OPENAI_MATCH_MODEL", "gpt-4o-mini"),
        openai_digest_model=_env("OPENAI_DIGEST_MODEL", "gpt-4o"),
        ai_max_concurrent=_env_int("AI_MAX_CONCURRENT", 5),
        ai_batch_size=_env_int("AI_BATCH_SIZE", 40),
        # SMTP
        smtp_host=_env("SMTP_HOST", ""),
        smtp_port=_env_int("SMTP_PORT", 587),
        smtp_user=_env("SMTP_USER", ""),
        smtp_password=_env("SMTP_PASSWORD", ""),
        smtp_from_email=_env("SMTP_FROM_EMAIL", ""),
        smtp_from_name=_env("SMTP_FROM_NAME", "Global News Dashboard"),
        smtp_use_tls=_env_bool("SMTP_USE_TLS", True),
        # Telegram
        telegram_bot_token=_env("TELEGRAM_BOT_TOKEN", ""),
        # Social Sources
        telegram_source_bot_token=_env("TELEGRAM_SOURCE_BOT_TOKEN", ""),
        reddit_client_id=_env("REDDIT_CLIENT_ID", ""),
        reddit_client_secret=_env("REDDIT_CLIENT_SECRET", ""),
        youtube_api_key=_env("YOUTUBE_API_KEY", ""),
        # Academic Sources
        crossref_mailto=_env("CROSSREF_MAILTO", ""),
    )


settings = load_settings()
