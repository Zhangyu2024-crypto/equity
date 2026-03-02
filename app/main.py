from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.ai.pipeline import AIPipeline
from app.ai.smart_pipeline import SmartPipeline
from app.config import settings
from app.database import AsyncSessionLocal, engine, init_db
from app.notifications.dispatcher import NotificationDispatcher
from app.routers.admin import router as admin_router
from app.routers.admin_sources import router as admin_sources_router
from app.routers.api import router as api_router
from app.routers.auth import router as auth_router
from app.routers.channels import router as channels_router
from app.routers.digests import router as digests_router
from app.routers.pages import router as pages_router
from app.routers.smart_subscriptions import router as smart_subscriptions_router
from app.routers.subscriptions import router as subscriptions_router
from app.scheduler import Aggregator, create_scheduler

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
)

BASE_DIR = Path(__file__).resolve().parent


@asynccontextmanager
async def lifespan(application: FastAPI):
    # Startup
    await init_db()
    application.state.templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))
    application.state.aggregator = Aggregator(session_factory=AsyncSessionLocal)
    await application.state.aggregator.reload_sources()
    application.state.ai_pipeline = AIPipeline(session_factory=AsyncSessionLocal)
    application.state.smart_pipeline = SmartPipeline(session_factory=AsyncSessionLocal)
    application.state.notification_dispatcher = NotificationDispatcher(
        session_factory=AsyncSessionLocal,
    )
    application.state.scheduler = create_scheduler(
        application.state.aggregator,
        ai_pipeline=application.state.ai_pipeline,
        smart_pipeline=application.state.smart_pipeline,
        notification_dispatcher=application.state.notification_dispatcher,
    )
    application.state.scheduler.start()
    logging.getLogger(__name__).info(
        "Scheduler started — polling every %ds", settings.poll_interval_seconds,
    )

    yield

    # Shutdown
    application.state.scheduler.shutdown(wait=False)
    await engine.dispose()


# ── Rate limiter ──────────────────────────────────────────────
limiter = Limiter(key_func=get_remote_address)

app = FastAPI(title=settings.app_name, lifespan=lifespan)
app.state.limiter = limiter


@app.exception_handler(RateLimitExceeded)
async def _rate_limit_handler(request: Request, exc: RateLimitExceeded) -> Response:
    return Response(
        content='{"detail":"Rate limit exceeded. Please try again later."}',
        status_code=429,
        media_type="application/json",
    )


# ── CORS ──────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Restrict in production via env
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
app.include_router(pages_router)
app.include_router(admin_router)
app.include_router(admin_sources_router)
app.include_router(api_router)
app.include_router(auth_router)
app.include_router(subscriptions_router)
app.include_router(smart_subscriptions_router)
app.include_router(digests_router)
app.include_router(channels_router)


@app.get("/healthz", tags=["ops"])
async def healthz() -> dict[str, str]:
    return {"status": "ok"}
