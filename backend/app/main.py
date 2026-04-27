from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from app.api.routes import router
from app.core.database import engine, Base

# Import all models so Base.metadata knows about them
from app.models import kpi, anomaly, narrative, briefing  # noqa: F401

from app.core.seeder import seed_kpis
from app.services.anomaly_detector import AnomalyDetector
from app.services.briefing_scheduler import start_scheduler, stop_scheduler
from app.core.database import AsyncSessionLocal

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create all DB tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Seed mock KPI data (idempotent)
    await seed_kpis()

    # Seed mock anomaly alerts (idempotent)
    async with AsyncSessionLocal() as session:
        await AnomalyDetector.run_detection_cycle(session)

    # Start APScheduler for morning/night briefings
    start_scheduler()

    yield

    # Shutdown scheduler gracefully
    stop_scheduler()

app = FastAPI(
    title="Reporting AI — Alphabet Inc.",
    version="2.0.0",
    description="Financial Intelligence Platform with AI Narratives, KPI Tracking, Anomaly Detection & Board Packs.",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix="/api/v1")

@app.get("/health")
def health_check():
    return {"status": "healthy"}
