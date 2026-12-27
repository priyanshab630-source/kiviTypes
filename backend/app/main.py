from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api.router import api_router
from app.core.config import get_settings
from app.core.rate_limit import RateLimitMiddleware
from app.db.seed import seed_mood_categories
from app.db.session import SessionLocal, engine
from app.integrations.sarvam import SarvamError, SarvamNotConfigured
from app.integrations.media_provider import image_generation_configured, video_generation_configured
from app.integrations.storage import StorageError
from app.integrations.video import VideoGenerationError
from app.workers.scheduler import run_cycle

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("dor")
settings = get_settings()
scheduler: BackgroundScheduler | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global scheduler
    if settings.auto_create_tables:
        from app.db.base import Base
        from app.models import models  # noqa: F401

        Base.metadata.create_all(bind=engine)
    try:
        db = SessionLocal()
        try:
            seed_mood_categories(db)
        finally:
            db.close()
    except Exception:
        logger.exception("Could not seed mood categories; run alembic upgrade head first.")
    if settings.enable_scheduler:
        scheduler = BackgroundScheduler(timezone="UTC")
        scheduler.add_job(run_cycle, "interval", seconds=settings.scheduler_interval_seconds, id="dor-cycle", max_instances=1, coalesce=True)
        scheduler.start()
        logger.info("In-process scheduler started")
    yield
    if scheduler is not None:
        scheduler.shutdown(wait=False)


app = FastAPI(
    title="DOR API",
    description="DOR (डोर) — Connected by the little things. AI-powered family connection, mood and memory sharing.",
    version="1.0.0",
    lifespan=lifespan,
)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(api_router)


@app.exception_handler(SarvamNotConfigured)
async def sarvam_not_configured_handler(request: Request, exc: SarvamNotConfigured):
    return JSONResponse(status_code=503, content={"detail": exc.message, "provider": "sarvam", "code": "not_configured"})


@app.exception_handler(SarvamError)
async def sarvam_error_handler(request: Request, exc: SarvamError):
    status_code = 422 if exc.status_code == 400 else 502
    return JSONResponse(
        status_code=status_code,
        content={"detail": exc.message, "provider": "sarvam", "provider_status": exc.status_code, "code": exc.code},
    )


@app.exception_handler(StorageError)
async def storage_error_handler(request: Request, exc: StorageError):
    return JSONResponse(status_code=503, content={"detail": "Media storage is temporarily unavailable."})


@app.exception_handler(VideoGenerationError)
async def video_error_handler(request: Request, exc: VideoGenerationError):
    return JSONResponse(status_code=500, content={"detail": "The memory video could not be generated. Please try again."})


@app.get("/health")
def health():
    db_ok = True
    try:
        db = SessionLocal()
        try:
            db.execute(text("SELECT 1"))
        finally:
            db.close()
    except Exception:
        db_ok = False
    return {
        "status": "ok" if db_ok else "degraded",
        "service": "dor-api",
        "version": "1.0.0",
        "time": datetime.now(timezone.utc).isoformat(),
        "database": "ok" if db_ok else "unavailable",
        "sarvam_configured": bool(settings.sarvam_api_key),
        "image_provider_configured": image_generation_configured(),
        "video_provider_configured": video_generation_configured(),
        "storage_backend": settings.storage_backend,
    }


@app.get("/")
def root():
    return {
        "name": "DOR",
        "tagline": "Connected by the little things.",
        "docs": "/docs",
        "health": "/health",
    }
