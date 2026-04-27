"""
API v1 — Central Router
========================
LLM CONTEXT: Register all module routers here.
To add a new module: import its router and include_router below.
"""

from fastapi import APIRouter

from app.modules.connector_hub.router import router as connectors_router
from app.modules.kpi_engine.router import router as kpi_router
from app.modules.anomaly_engine.router import router as anomaly_router
from app.modules.narrative_engine.router import router as narrative_router
from app.modules.report_generator.router import router as reports_router
from app.modules.qa_engine.router import router as qa_router

api_router = APIRouter()

api_router.include_router(connectors_router)
api_router.include_router(kpi_router)
api_router.include_router(anomaly_router)
api_router.include_router(narrative_router)
api_router.include_router(reports_router)
api_router.include_router(qa_router)
