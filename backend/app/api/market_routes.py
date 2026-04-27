from fastapi import APIRouter, Body
from app.services.market_watch import market_watch_agent, MarketSignal
from typing import List

router = APIRouter()

@router.get("/signals", response_model=List[MarketSignal])
async def get_signals():
    """Get the latest market signals."""
    return await market_watch_agent.get_signals()

@router.post("/signals", response_model=MarketSignal)
async def add_signal(
    title: str = Body(...),
    source: str = Body(...),
    impact_areas: List[str] = Body(...)
):
    """Inject a new market signal manually."""
    return await market_watch_agent.add_signal(title, source, impact_areas)
