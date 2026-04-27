from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.services.board_pack import board_pack_engine, BoardPack
from app.services.kpi_service import KPIService
from app.services.anomaly_detector import AnomalyDetector
from pydantic import BaseModel

class BoardPackRequest(BaseModel):
    persona: str = "BOARD"

router = APIRouter()

@router.post("/generate", response_model=BoardPack)
async def generate_board_pack(request: BoardPackRequest, db: AsyncSession = Depends(get_db)):
    """Generate a full 8-section board pack for the specified persona."""
    kpis = await KPIService.get_latest_kpis(db, limit=50)
    anomalies = await AnomalyDetector.get_active_alerts(db)
    kpi_dicts = [{"metric": k.metric_name, "value": k.value, "unit": k.unit, "department": k.department} for k in kpis]
    anomaly_dicts = [{"metric": a.metric_name, "severity": a.severity, "description": a.description} for a in anomalies]
    return await board_pack_engine.generate(kpi_dicts, anomaly_dicts, request.persona)
