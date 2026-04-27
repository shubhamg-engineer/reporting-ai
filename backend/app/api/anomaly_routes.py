from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
from app.core.database import get_db
from app.schemas.anomaly import AnomalyResponse
from app.services.anomaly_detector import AnomalyDetector

router = APIRouter()

@router.get("/active", response_model=List[AnomalyResponse])
async def get_active_anomalies(limit: int = 50, db: AsyncSession = Depends(get_db)):
    return await AnomalyDetector.get_active_alerts(db, limit)

@router.get("/history", response_model=List[AnomalyResponse])
async def get_anomaly_history(limit: int = 50, db: AsyncSession = Depends(get_db)):
    return await AnomalyDetector.get_history(db, limit)

@router.post("/{alert_id}/resolve", response_model=AnomalyResponse)
async def resolve_anomaly(alert_id: int, db: AsyncSession = Depends(get_db)):
    alert = await AnomalyDetector.resolve_alert(db, alert_id)
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found or already resolved")
    return alert
