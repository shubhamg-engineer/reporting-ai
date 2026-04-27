from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.schemas.narrative import NarrativeRequest, NarrativeResponse
from app.services.narrative_engine import narrative_engine
from app.services.persona_router import persona_router
from app.services.kpi_service import KPIService
from pydantic import BaseModel
from typing import Optional

class PersonaFormatRequest(BaseModel):
    persona: str = "CEO"

router = APIRouter()

@router.post("/generate", response_model=NarrativeResponse)
async def generate_narrative(request: NarrativeRequest):
    """Generate an AI narrative explaining KPI data for a specific persona."""
    return await narrative_engine.generate_narrative(request)

@router.get("/latest", response_model=NarrativeResponse)
async def get_latest_narrative():
    """Get the most recent cached narrative report."""
    return await narrative_engine.get_latest()

@router.get("/history")
async def get_narrative_history(limit: int = 10, db: AsyncSession = Depends(get_db)):
    """Get history of generated narrative reports from DB."""
    from sqlalchemy.future import select
    from sqlalchemy import desc
    from app.models.narrative import NarrativeReport
    result = await db.execute(
        select(NarrativeReport).order_by(desc(NarrativeReport.created_at)).limit(limit)
    )
    reports = result.scalars().all()
    return [
        {
            "id": r.id,
            "headline": r.headline,
            "summary": r.summary,
            "persona": r.persona,
            "confidence": r.confidence,
            "created_at": r.created_at,
        }
        for r in reports
    ]

@router.get("/explain/{metric}")
async def explain_metric(metric: str, db: AsyncSession = Depends(get_db)):
    """Generate a focused AI explanation for a single metric trend."""
    history = await KPIService.get_kpi_history(db, metric_name=metric, limit=7)
    if not history:
        return {"error": f"No data found for metric '{metric}'"}
    kpi_dicts = [{"metric_name": k.metric_name, "value": k.value, "unit": k.unit, "timestamp": k.timestamp.isoformat()} for k in history]
    narrative = await narrative_engine.generate_narrative(
        NarrativeRequest(kpis=kpi_dicts, persona="CFO", context=f"Explain the trend for {metric} over the last 7 days.")
    )
    return {"metric": metric, "explanation": narrative.summary, "kpi_narratives": narrative.kpi_narratives}

@router.post("/persona-format")
async def format_for_persona(request: PersonaFormatRequest, db: AsyncSession = Depends(get_db)):
    """Format the latest narrative specifically for a given persona."""
    latest = await narrative_engine.get_latest()
    narrative_data = {
        "headline": latest.headline,
        "summary": latest.summary,
        "kpi_narratives": [k.model_dump() for k in latest.kpi_narratives],
        "anomalies": [a.model_dump() for a in latest.anomalies],
        "confidence": latest.confidence,
    }
    return await persona_router.format_for_persona(request.persona, narrative_data)

