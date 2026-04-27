from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.services.nl_query import nl_query_engine, QueryRequest, QueryResponse
from app.services.kpi_service import KPIService

router = APIRouter()

@router.post("/", response_model=QueryResponse)
async def ask_question(request: QueryRequest, db: AsyncSession = Depends(get_db)):
    """Ask the Reporting AI a question about financial data."""
    # Fetch recent context to inject
    context = await KPIService.get_latest_kpis(db, limit=20)
    return await nl_query_engine.ask(request, context)
