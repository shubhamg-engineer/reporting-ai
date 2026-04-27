from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
from app.core.database import get_db
from app.services.briefing_scheduler import get_briefing_history, manual_trigger
from pydantic import BaseModel
from datetime import datetime
from typing import Optional, Any

class BriefingResponse(BaseModel):
    id: int
    trigger_type: str
    persona: str
    delivered_at: datetime
    status: str
    report_json: Optional[Any] = None

    class Config:
        from_attributes = True

class BriefingTriggerRequest(BaseModel):
    persona: str = "CEO"

router = APIRouter()

@router.get("/history", response_model=List[BriefingResponse])
async def get_history(limit: int = 20, db: AsyncSession = Depends(get_db)):
    """Get history of all past briefings."""
    return await get_briefing_history(db, limit)

@router.post("/trigger")
async def trigger_briefing(request: BriefingTriggerRequest, db: AsyncSession = Depends(get_db)):
    """Manually trigger a briefing for a given persona."""
    await manual_trigger(db, request.persona)
    return {"status": "success", "message": f"Briefing triggered for {request.persona}"}

@router.get("/schedule")
async def get_schedule():
    """Get the upcoming briefing schedule."""
    return {
        "schedule": [
            {"time": "07:00 IST", "trigger": "SCHEDULED_MORNING", "persona": "CEO"},
            {"time": "21:00 IST", "trigger": "SCHEDULED_NIGHT", "persona": "CFO"},
        ],
        "event_triggers": ["ANOMALY_DETECTED", "BUDGET_BREACH", "MANUAL"]
    }
