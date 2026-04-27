"""
Module Routers — All FastAPI routers for Reporting AI
======================================================
Each router is in its own module file for separation.
This file provides stub routers for modules not yet fully implemented.
"""

# ── Connector Hub Router ──────────────────────────────────────────────────────
from fastapi import APIRouter, File, Form, UploadFile, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel, Field
from typing import Optional
from datetime import date, datetime, timezone
import json

from app.core.database import get_db
from app.models.models import (
    DataSourceSync, Anomaly, AnomalySeverity, GeneratedReport,
    ReportType, ReportStatus, NarrativeRecord, NarrativeType,
)
from sqlalchemy import select, desc, and_

# ─────────────────────────────────────────────────────────────────────────────
# CONNECTOR HUB
# ─────────────────────────────────────────────────────────────────────────────

_conn_router = APIRouter(prefix="/connectors", tags=["connector-hub"])

@_conn_router.get("")
async def list_connectors():
    """List all registered connectors with health status."""
    from app.modules.connector_hub.hub import connector_hub
    from app.modules.connector_hub.connectors import csv_connector  # trigger registration
    connectors = []
    for source_id, klass in connector_hub.REGISTRY.items():
        instance = klass()
        healthy = await instance.health_check()
        last_sync = await instance.get_last_sync()
        connectors.append({
            "source_id": source_id,
            "healthy": healthy,
            "last_sync": last_sync.isoformat() if last_sync else None,
        })
    return {"connectors": connectors}

@_conn_router.post("/upload")
async def upload_file(
    file: UploadFile = File(...),
    entity_id: str = Form(...),
    date_from: date = Form(...),
    date_to: date = Form(...),
    column_mapping: Optional[str] = Form(None),
):
    """Upload CSV or Excel file for one-time ingest."""
    from app.modules.connector_hub.connectors.csv_connector import CSVConnector
    content = await file.read()
    col_map = json.loads(column_mapping) if column_mapping else None
    connector = CSVConnector()
    rows = await connector.fetch(
        entity_id=entity_id, date_from=date_from, date_to=date_to,
        file_content=content, filename=file.filename, column_mapping=col_map
    )
    validation = connector.validate(rows)
    if not validation.passed:
        raise HTTPException(status_code=422, detail=validation.issues)
    from app.modules.connector_hub.hub import connector_hub
    result = await connector_hub.sync(
        source_id="csv_upload", entity_id=entity_id,
        date_from=date_from, date_to=date_to,
    )
    return {"rows_ingested": result.rows_ingested, "rows_rejected": result.rows_rejected, "status": result.status}

@_conn_router.post("/webhook/{source_id}")
async def webhook_receiver(source_id: str, payload: dict):
    """Receive push events from ERP or accounting software."""
    # Phase 2: implement per-source JSON parsing
    return {"status": "received", "source_id": source_id}

# ─────────────────────────────────────────────────────────────────────────────
# KPI ENGINE
# ─────────────────────────────────────────────────────────────────────────────

_kpi_router = APIRouter(prefix="/kpis", tags=["kpi-engine"])

@_kpi_router.get("/dashboard")
async def kpi_dashboard(entity_id: str = Query(...)):
    """Live KPI dashboard — all tiles with RAG status. Cached 60 minutes."""
    from app.modules.kpi_engine.engine import kpi_engine
    cache_key = f"kpi_dashboard:{entity_id}"
    from app.core.redis_client import memory_service
    cached = await memory_service.cache_get(cache_key)
    if cached:
        return {"kpis": cached, "cached": True}
    data = await kpi_engine.get_dashboard_snapshot(entity_id)
    await memory_service.cache_set(cache_key, data)
    return {"kpis": data, "cached": False}

@_kpi_router.get("/{kpi_name}/history")
async def kpi_history(
    kpi_name: str,
    entity_id: str = Query(...),
    months: int = Query(12, le=36),
):
    """Time-series of a single KPI for the past N months."""
    from app.modules.kpi_engine.engine import kpi_engine
    history = await kpi_engine.get_kpi_history(entity_id, kpi_name, months)
    return {"kpi_name": kpi_name, "history": history}

class ComputeKPIRequest(BaseModel):
    entity_id: str
    period_start: datetime
    period_end: datetime
    cash_balance: Optional[float] = None
    new_customers: Optional[int] = None
    arpu: Optional[float] = None
    churn_rate: Optional[float] = None

@_kpi_router.post("/compute")
async def compute_kpis(req: ComputeKPIRequest):
    """Trigger manual KPI computation for a period."""
    from app.modules.kpi_engine.engine import kpi_engine
    from app.models.models import PeriodType
    result = await kpi_engine.compute_all(
        entity_id=req.entity_id,
        period_start=req.period_start,
        period_end=req.period_end,
        cash_balance=req.cash_balance,
        new_customers=req.new_customers,
        arpu=req.arpu,
        churn_rate=req.churn_rate,
    )
    return {"status": "computed", "kpis": {k: round(v, 2) for k, v in result.items() if isinstance(v, float)}}

# ─────────────────────────────────────────────────────────────────────────────
# ANOMALY ENGINE
# ─────────────────────────────────────────────────────────────────────────────

_anomaly_router = APIRouter(prefix="/anomalies", tags=["anomaly-engine"])

@_anomaly_router.get("")
async def list_anomalies(
    entity_id: str = Query(...),
    severity: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    """List unacknowledged anomalies for the dashboard."""
    from app.modules.anomaly_engine.engine import anomaly_engine
    min_sev = AnomalySeverity[severity.upper()] if severity else AnomalySeverity.WATCH
    return {"anomalies": await anomaly_engine.get_active_anomalies(entity_id, min_sev)}

@_anomaly_router.post("/run")
async def run_anomaly_detection(entity_id: str = Query(...)):
    """Manually trigger anomaly detection for an entity."""
    from app.modules.anomaly_engine.engine import anomaly_engine
    detected = await anomaly_engine.run_detection(entity_id)
    return {"detected": len(detected), "anomalies": detected}

@_anomaly_router.post("/{anomaly_id}/acknowledge")
async def acknowledge_anomaly(
    anomaly_id: str,
    acknowledged_by: str,
    db: AsyncSession = Depends(get_db),
):
    """Mark an anomaly as reviewed/acknowledged."""
    stmt = select(Anomaly).where(Anomaly.id == anomaly_id)
    result = await db.execute(stmt)
    anomaly = result.scalar_one_or_none()
    if not anomaly:
        raise HTTPException(status_code=404, detail="Anomaly not found")
    anomaly.is_acknowledged = True
    anomaly.acknowledged_by = acknowledged_by
    anomaly.acknowledged_at = datetime.now(timezone.utc)
    db.add(anomaly)
    await db.commit()
    return {"status": "acknowledged", "anomaly_id": anomaly_id}

# ─────────────────────────────────────────────────────────────────────────────
# NARRATIVE ENGINE
# ─────────────────────────────────────────────────────────────────────────────

_narrative_router = APIRouter(prefix="/narratives", tags=["narrative-engine"])

class NarrativeRequest(BaseModel):
    narrative_type: str = Field(..., examples=["executive_summary", "founder_pulse", "investor_update"])
    audience: str = Field(..., examples=["board", "investor", "founder", "cfo"])
    period_label: str = Field(..., examples=["2025-10", "October 2025"])
    kpi_data: dict
    entity_id: str
    anomalies: Optional[list] = None
    section_name: Optional[str] = None

@_narrative_router.post("/generate")
async def generate_narrative(req: NarrativeRequest):
    """Generate Groq narrative for a report section or full report."""
    from app.modules.narrative_engine.engine import narrative_engine
    try:
        nt = NarrativeType[req.narrative_type.upper()]
    except KeyError:
        raise HTTPException(status_code=400, detail=f"Unknown narrative_type: {req.narrative_type}")

    output = await narrative_engine.generate(
        narrative_type=nt,
        audience=req.audience,
        period_label=req.period_label,
        kpi_data=req.kpi_data,
        anomalies=req.anomalies,
        entity_id=req.entity_id,
        section_name=req.section_name,
    )
    return {
        "content": output.content,
        "word_count": output.word_count,
        "model_used": output.model_used,
        "had_prior_context": output.had_prior_context,
        "validation_passed": output.validation_passed,
    }

# ─────────────────────────────────────────────────────────────────────────────
# REPORT GENERATOR
# ─────────────────────────────────────────────────────────────────────────────

_reports_router = APIRouter(prefix="/reports", tags=["report-generator"])

class GenerateReportRequest(BaseModel):
    report_type: str = Field(..., examples=["BOARD_PACK", "INVESTOR_REPORT", "PL_SUMMARY"])
    entity_id: str
    period_start: datetime
    period_end: datetime
    audience: Optional[str] = None

@_reports_router.post("/generate")
async def generate_report(req: GenerateReportRequest):
    """
    Generate a report on-demand. Enqueues as async Celery task.
    Returns report_id immediately. Poll GET /reports/{id} for status.
    """
    try:
        rt = ReportType[req.report_type.upper()]
    except KeyError:
        raise HTTPException(status_code=400, detail=f"Unknown report_type: {req.report_type}")

    async with AsyncSessionLocal() as db:
        from app.core.database import AsyncSessionLocal
        report = GeneratedReport(
            report_type=rt,
            period_label=req.period_start.strftime("%B %Y"),
            period_start=req.period_start,
            period_end=req.period_end,
            audience=req.audience,
            status=ReportStatus.PENDING,
            entity_id=req.entity_id,
        )
        db.add(report)
        await db.commit()
        await db.refresh(report)
        report_id = report.id

    # Trigger async generation (Phase 2: Celery task)
    # from app.tasks.report_tasks import generate_report_task
    # generate_report_task.delay(report_id)

    return {"report_id": report_id, "status": "pending",
            "message": "Report queued. Poll GET /reports/{report_id} for status."}

@_reports_router.get("")
async def list_reports(
    entity_id: str = Query(...),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(GeneratedReport).where(
        GeneratedReport.entity_id == entity_id
    ).order_by(desc(GeneratedReport.generated_at)).limit(50)
    result = await db.execute(stmt)
    reports = result.scalars().all()
    return {"reports": [
        {
            "id": r.id, "type": r.report_type, "period": r.period_label,
            "status": r.status, "audience": r.audience,
            "generated_at": r.generated_at.isoformat(),
        }
        for r in reports
    ]}

@_reports_router.get("/{report_id}")
async def get_report(report_id: str, db: AsyncSession = Depends(get_db)):
    stmt = select(GeneratedReport).where(GeneratedReport.id == report_id)
    result = await db.execute(stmt)
    report = result.scalar_one_or_none()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    return {
        "id": report.id, "type": report.report_type,
        "period": report.period_label, "status": report.status,
        "storage_path": report.storage_path,
        "generated_at": report.generated_at.isoformat(),
    }

@_reports_router.get("/mis-dashboard")
async def mis_dashboard(entity_id: str = Query(...)):
    """Live MIS dashboard — KPIs + anomalies + compliance score."""
    from app.modules.kpi_engine.engine import kpi_engine
    from app.modules.anomaly_engine.engine import anomaly_engine
    kpis     = await kpi_engine.get_dashboard_snapshot(entity_id)
    anomalies = await anomaly_engine.get_active_anomalies(entity_id, AnomalySeverity.WATCH)
    return {
        "kpis": kpis,
        "anomalies": anomalies,
        "as_of": datetime.now(timezone.utc).isoformat(),
    }

# ─────────────────────────────────────────────────────────────────────────────
# Q&A ENGINE
# ─────────────────────────────────────────────────────────────────────────────

_qa_router = APIRouter(prefix="/qa", tags=["report-qa"])

class QARequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=1000)
    user_id: str
    user_role: str = "cfo"
    entity_id: str

@_qa_router.post("/{report_id}")
async def ask_report(report_id: str, req: QARequest):
    """Ask a natural language question about a specific report."""
    from app.modules.qa_engine.engine import qa_engine
    return await qa_engine.ask(
        report_id=report_id,
        question=req.question,
        user_id=req.user_id,
        user_role=req.user_role,
        entity_id=req.entity_id,
    )

# ── Export all routers ────────────────────────────────────────────────────────
from app.modules.connector_hub import router as _ch_mod
from app.modules.kpi_engine import router as _kpi_mod
from app.modules.anomaly_engine import router as _anom_mod
from app.modules.narrative_engine import router as _narr_mod
from app.modules.report_generator import router as _rep_mod
from app.modules.qa_engine import router as _qa_mod
