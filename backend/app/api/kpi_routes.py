from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import desc
from typing import List, Optional
from app.core.database import get_db
from app.schemas.kpi import KPISnapshotCreate, KPISnapshotResponse
from app.services.kpi_service import KPIService
from app.models.kpi import KPISnapshot

router = APIRouter()

@router.get("/snapshot", response_model=List[KPISnapshotResponse])
async def get_snapshot(db: AsyncSession = Depends(get_db)):
    """Get a single current snapshot of ALL KPIs (one per metric, latest value)."""
    all_kpis = await KPIService.get_latest_kpis(db, limit=500)
    seen = {}
    for kpi in all_kpis:
        if kpi.metric_name not in seen:
            seen[kpi.metric_name] = kpi
    return list(seen.values())

@router.post("/ingest", response_model=KPISnapshotResponse)
async def ingest_kpi(kpi_data: KPISnapshotCreate, db: AsyncSession = Depends(get_db)):
    """Ingest a new KPI snapshot."""
    return await KPIService.ingest_kpi(db, kpi_data)

@router.get("/latest", response_model=List[KPISnapshotResponse])
async def get_latest_kpis(limit: int = 100, db: AsyncSession = Depends(get_db)):
    """Get the most recent KPI snapshots (raw, time-ordered)."""
    return await KPIService.get_latest_kpis(db, limit)

@router.get("/history/{metric_name}", response_model=List[KPISnapshotResponse])
async def get_kpi_history(metric_name: str, limit: int = 30, db: AsyncSession = Depends(get_db)):
    """Get historical data for a specific KPI."""
    return await KPIService.get_kpi_history(db, metric_name, limit)

@router.get("/department/{dept}", response_model=List[KPISnapshotResponse])
async def get_department_kpis(dept: str, limit: int = 100, db: AsyncSession = Depends(get_db)):
    """Get all KPIs scoped to a single department cost centre."""
    return await KPIService.get_department_kpis(db, dept, limit)

@router.get("/budget-vs-actual", response_model=List[KPISnapshotResponse])
async def get_budget_vs_actual(db: AsyncSession = Depends(get_db)):
    """Get variance for all cost centres in current period."""
    return await KPIService.get_budget_vs_actual(db)

@router.get("/trend")
async def get_kpi_trend(
    metric: str = Query(..., description="Metric name, e.g. Revenue"),
    window: str = Query("30d", description="Rolling window: 7d, 14d, 30d, 90d"),
    db: AsyncSession = Depends(get_db)
):
    """
    Get historical series for any KPI over a rolling window.
    Returns time-series with value, delta_mom, delta_yoy, vs_budget.
    """
    window_map = {"7d": 7, "14d": 14, "30d": 30, "90d": 90}
    days = window_map.get(window, 30)
    history = await KPIService.get_kpi_history(db, metric_name=metric, limit=days)
    return {
        "metric": metric,
        "window": window,
        "points": [
            {
                "timestamp": k.timestamp,
                "value": k.value,
                "unit": k.unit,
                "delta_mom": k.delta_mom,
                "delta_yoy": k.delta_yoy,
                "vs_budget": k.vs_budget,
                "source": k.source,
            }
            for k in reversed(history)   # chronological order
        ]
    }

@router.get("/compare")
async def compare_metrics(
    metrics: str = Query(..., description="Comma-separated metric names, e.g. Revenue,EBITDA"),
    window: str = Query("30d", description="Rolling window: 7d, 14d, 30d, 90d"),
    db: AsyncSession = Depends(get_db)
):
    """
    Multi-metric comparison — returns aligned time-series for charting.
    """
    window_map = {"7d": 7, "14d": 14, "30d": 30, "90d": 90}
    days = window_map.get(window, 30)
    metric_list = [m.strip() for m in metrics.split(",")]

    result = {}
    for metric in metric_list:
        history = await KPIService.get_kpi_history(db, metric_name=metric, limit=days)
        result[metric] = [
            {"timestamp": k.timestamp, "value": k.value, "unit": k.unit}
            for k in reversed(history)
        ]
    return {"window": window, "metrics": result}

@router.get("/departments")
async def list_departments(db: AsyncSession = Depends(get_db)):
    """Return list of all unique departments with their latest snapshot count."""
    from sqlalchemy import func
    q = await db.execute(
        select(KPISnapshot.department, func.count(KPISnapshot.id).label("count"))
        .group_by(KPISnapshot.department)
    )
    rows = q.all()
    return [{"department": r[0], "kpi_count": r[1]} for r in rows]

@router.post("/refresh")
async def refresh_kpis(db: AsyncSession = Depends(get_db)):
    """Force re-computation from sources — admin use."""
    await KPIService.refresh_kpis(db)
    return {"status": "success", "message": "KPIs refreshed from sources"}
