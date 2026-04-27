from fastapi import APIRouter
from app.api import kpi_routes, narrative_routes, nlquery_routes, anomaly_routes, briefing_routes, market_routes, boardpack_routes, ws_routes, integration_routes

router = APIRouter()

router.include_router(kpi_routes.router,          prefix="/kpi",          tags=["KPIs"])
router.include_router(narrative_routes.router,    prefix="/narrative",    tags=["Narratives"])
router.include_router(nlquery_routes.router,      prefix="/query",        tags=["NL Query"])
router.include_router(anomaly_routes.router,      prefix="/anomalies",    tags=["Anomalies"])
router.include_router(briefing_routes.router,     prefix="/briefings",    tags=["Briefings"])
router.include_router(market_routes.router,       prefix="/market",       tags=["Market Watch"])
router.include_router(boardpack_routes.router,    prefix="/boardpack",    tags=["Board Pack"])
router.include_router(ws_routes.router,           prefix="/ws",           tags=["WebSockets"])
router.include_router(integration_routes.router,  prefix="/integrations", tags=["Integrations"])
