"""
Reporting AI — FastAPI Application Entry Point
================================================
Finance AI System | Alphabet Inc.

LLM CONTEXT: This file bootstraps the Reporting AI system.
All module routers registered here. Lifespan handles DB init,
Redis ping, and scheduler start. Keep this file thin.
"""

from contextlib import asynccontextmanager
import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from app.core.config import settings
from app.core.database import engine, Base
from app.core.redis_client import redis_client
from app.core.scheduler import scheduler
from app.api.v1.routes import api_router

logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # ── Startup ───────────────────────────────────────────────────────────────
    logger.info("reporting_ai.startup", env=settings.ENVIRONMENT)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("database.tables_ready")

    await redis_client.ping()
    logger.info("redis.connected")

    scheduler.start()
    logger.info("scheduler.started")

    yield

    # ── Shutdown ──────────────────────────────────────────────────────────────
    scheduler.shutdown()
    await redis_client.close()
    await engine.dispose()
    logger.info("reporting_ai.shutdown")


def create_app() -> FastAPI:
    app = FastAPI(
        title="Reporting AI",
        description="Finance AI — Reporting module. KPI computation, anomaly detection, narrative intelligence, report generation.",
        version="1.0.0",
        docs_url="/docs" if settings.ENVIRONMENT != "production" else None,
        redoc_url=None,
        lifespan=lifespan,
    )

    app.add_middleware(CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
    app.add_middleware(GZipMiddleware, minimum_size=1000)

    app.include_router(api_router, prefix="/api/v1")

    @app.get("/health", tags=["system"])
    async def health():
        return {"status": "ok", "service": "reporting-ai", "version": "1.0.0"}

    return app


app = create_app()
