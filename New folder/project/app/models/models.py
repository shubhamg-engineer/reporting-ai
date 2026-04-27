"""
ORM Models — Reporting AI
==========================
All database tables. PostgreSQL for master data.
TimescaleDB hypertable for KPI snapshots (created via migration).

LLM CONTEXT:
- NormalisedTransaction  → all financial transactions after connector normalisation
- KPISnapshot            → computed KPI values per period (TimescaleDB hypertable)
- Anomaly                → detected statistical deviations with Groq explanations
- GeneratedReport        → metadata for every report produced
- NarrativeRecord        → stored Groq narratives for memory continuity
- ReportQASession        → Q&A session linked to a report
- BudgetEntry            → uploaded budget values for variance computation
- DataSourceSync         → connector sync history and health
"""

import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean, Column, DateTime, Enum as SAEnum, Float,
    ForeignKey, Integer, Numeric, String, Text, JSON, Index,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.core.database import Base


def now_utc(): return datetime.now(timezone.utc)
def new_uuid(): return str(uuid.uuid4())


# ── Enums ─────────────────────────────────────────────────────────────────────

class TransactionCategory(str, enum.Enum):
    REVENUE     = "REVENUE"
    COGS        = "COGS"
    OPEX        = "OPEX"
    CAPEX       = "CAPEX"
    TAX         = "TAX"
    TRANSFER    = "TRANSFER"
    OTHER       = "OTHER"

class PeriodType(str, enum.Enum):
    DAILY       = "DAILY"
    WEEKLY      = "WEEKLY"
    MONTHLY     = "MONTHLY"
    QUARTERLY   = "QUARTERLY"
    ANNUAL      = "ANNUAL"

class AnomalySeverity(str, enum.Enum):
    WATCH       = "WATCH"
    ALERT       = "ALERT"
    CRITICAL    = "CRITICAL"

class AnomalyDirection(str, enum.Enum):
    ABOVE_BASELINE = "ABOVE_BASELINE"
    BELOW_BASELINE = "BELOW_BASELINE"

class AnomalyUrgency(str, enum.Enum):
    IMMEDIATE   = "IMMEDIATE"
    THIS_WEEK   = "THIS_WEEK"
    MONITOR     = "MONITOR"

class ReportType(str, enum.Enum):
    MIS_DASHBOARD   = "MIS_DASHBOARD"
    BOARD_PACK      = "BOARD_PACK"
    INVESTOR_REPORT = "INVESTOR_REPORT"
    PL_SUMMARY      = "PL_SUMMARY"
    CASH_FLOW       = "CASH_FLOW"
    KPI_SCORECARD   = "KPI_SCORECARD"
    FOUNDER_PULSE   = "FOUNDER_PULSE"

class ReportStatus(str, enum.Enum):
    PENDING     = "PENDING"
    GENERATING  = "GENERATING"
    READY       = "READY"
    FAILED      = "FAILED"

class NarrativeType(str, enum.Enum):
    SECTION_NARRATIVE   = "SECTION_NARRATIVE"
    EXECUTIVE_SUMMARY   = "EXECUTIVE_SUMMARY"
    FOUNDER_PULSE       = "FOUNDER_PULSE"
    INVESTOR_UPDATE     = "INVESTOR_UPDATE"
    ANOMALY_NARRATIVE   = "ANOMALY_NARRATIVE"
    KPI_COMMENTARY      = "KPI_COMMENTARY"

class SyncStatus(str, enum.Enum):
    SUCCESS = "SUCCESS"
    FAILED  = "FAILED"
    PARTIAL = "PARTIAL"


# ── Models ────────────────────────────────────────────────────────────────────

class NormalisedTransaction(Base):
    """
    Every financial transaction after connector normalisation.
    All connectors (Tally, Zoho, CSV, webhook) write to this table.
    This is the single source of truth for all KPI computation.
    """
    __tablename__ = "normalised_transactions"

    id              = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    transaction_id  = Column(String(200), nullable=False)       # Source-native ID
    date            = Column(DateTime(timezone=True), nullable=False, index=True)
    amount          = Column(Numeric(18, 6), nullable=False)     # Signed
    currency        = Column(String(3), default="INR")
    category        = Column(SAEnum(TransactionCategory), nullable=False, index=True)
    sub_category    = Column(String(200), nullable=True)
    department      = Column(String(200), nullable=True, index=True)
    revenue_stream  = Column(String(200), nullable=True)
    counterparty    = Column(String(500), nullable=True)
    reference       = Column(String(200), nullable=True)
    notes           = Column(Text, nullable=True)
    source_id       = Column(String(100), nullable=False)        # Connector ID
    entity_id       = Column(String(36), nullable=False, index=True)
    ingested_at     = Column(DateTime(timezone=True), default=now_utc)

    __table_args__ = (
        Index("ix_transactions_entity_date", "entity_id", "date"),
        Index("ix_transactions_category_date", "category", "date"),
    )


class KPISnapshot(Base):
    """
    Computed KPI value for a period. TimescaleDB hypertable on period_start.
    LLM CONTEXT: Do NOT compute KPIs here — read from this table only.
    KPIs are written by kpi_engine after computation.
    """
    __tablename__ = "kpi_snapshots"

    id              = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    kpi_name        = Column(String(100), nullable=False, index=True)
    value           = Column(Float, nullable=False)
    period_start    = Column(DateTime(timezone=True), nullable=False, index=True)
    period_end      = Column(DateTime(timezone=True), nullable=False)
    period_type     = Column(SAEnum(PeriodType), nullable=False)
    budget_value    = Column(Float, nullable=True)
    variance_abs    = Column(Float, nullable=True)
    variance_pct    = Column(Float, nullable=True)
    entity_id       = Column(String(36), nullable=False, index=True)
    computed_at     = Column(DateTime(timezone=True), default=now_utc)

    __table_args__ = (
        Index("ix_kpi_entity_name_period", "entity_id", "kpi_name", "period_start"),
    )


class BudgetEntry(Base):
    """Budget values uploaded by finance team. Used to compute variance."""
    __tablename__ = "budget_entries"

    id          = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    kpi_name    = Column(String(100), nullable=False)
    period_start = Column(DateTime(timezone=True), nullable=False)
    period_end   = Column(DateTime(timezone=True), nullable=False)
    period_type  = Column(SAEnum(PeriodType), nullable=False)
    value        = Column(Float, nullable=False)
    entity_id    = Column(String(36), nullable=False)
    uploaded_by  = Column(String(255), nullable=True)
    uploaded_at  = Column(DateTime(timezone=True), default=now_utc)

    __table_args__ = (
        Index("ix_budget_entity_kpi_period", "entity_id", "kpi_name", "period_start"),
    )


class Anomaly(Base):
    """Statistical anomaly detected by the anomaly engine."""
    __tablename__ = "anomalies"

    id                  = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    kpi_name            = Column(String(100), nullable=False, index=True)
    detected_value      = Column(Float, nullable=False)
    baseline_mean       = Column(Float, nullable=False)
    baseline_std        = Column(Float, nullable=False)
    sigma_score         = Column(Float, nullable=False)
    severity            = Column(SAEnum(AnomalySeverity), nullable=False, index=True)
    direction           = Column(SAEnum(AnomalyDirection), nullable=False)
    period_start        = Column(DateTime(timezone=True), nullable=False)
    period_end          = Column(DateTime(timezone=True), nullable=False)

    # Groq-generated fields
    headline            = Column(String(200), nullable=True)
    explanation         = Column(Text, nullable=True)
    likely_causes       = Column(JSON, default=list)
    recommended_action  = Column(Text, nullable=True)
    urgency             = Column(SAEnum(AnomalyUrgency), nullable=True)

    is_acknowledged     = Column(Boolean, default=False)
    acknowledged_by     = Column(String(255), nullable=True)
    acknowledged_at     = Column(DateTime(timezone=True), nullable=True)
    entity_id           = Column(String(36), nullable=False, index=True)
    detected_at         = Column(DateTime(timezone=True), default=now_utc)


class GeneratedReport(Base):
    """Metadata record for every generated report."""
    __tablename__ = "generated_reports"

    id              = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    report_type     = Column(SAEnum(ReportType), nullable=False, index=True)
    period_label    = Column(String(50), nullable=False)         # e.g. "October 2025"
    period_start    = Column(DateTime(timezone=True), nullable=False)
    period_end      = Column(DateTime(timezone=True), nullable=False)
    audience        = Column(String(100), nullable=True)         # board | investor | cfo | founder
    status          = Column(SAEnum(ReportStatus), default=ReportStatus.PENDING)
    storage_path    = Column(String(1000), nullable=True)        # PDF file path or S3 key
    file_size_bytes = Column(Integer, nullable=True)
    data_snapshot   = Column(JSON, default=dict)                 # Full KPI+anomaly data used
    error_message   = Column(Text, nullable=True)
    entity_id       = Column(String(36), nullable=False, index=True)
    generated_by    = Column(String(255), default="SYSTEM")
    generated_at    = Column(DateTime(timezone=True), default=now_utc)
    delivered_at    = Column(DateTime(timezone=True), nullable=True)


class NarrativeRecord(Base):
    """
    Stored Groq narrative for memory continuity.
    Referenced when generating next month's report.
    """
    __tablename__ = "narrative_records"

    id              = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    narrative_type  = Column(SAEnum(NarrativeType), nullable=False)
    audience        = Column(String(50), nullable=False)         # board | investor | founder | cfo
    period_label    = Column(String(50), nullable=False)         # e.g. "2025-10"
    content         = Column(Text, nullable=False)               # The generated narrative text
    kpi_snapshot    = Column(JSON, default=dict)                 # KPI values at time of generation
    report_id       = Column(UUID(as_uuid=False), ForeignKey("generated_reports.id"), nullable=True)
    entity_id       = Column(String(36), nullable=False)
    model_used      = Column(String(100), nullable=True)
    created_at      = Column(DateTime(timezone=True), default=now_utc)

    __table_args__ = (
        Index("ix_narrative_entity_type_period", "entity_id", "narrative_type", "period_label"),
    )


class ReportQASession(Base):
    """Q&A session linked to a specific report."""
    __tablename__ = "report_qa_sessions"

    id          = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    report_id   = Column(UUID(as_uuid=False), ForeignKey("generated_reports.id"), nullable=False)
    user_id     = Column(String(255), nullable=False)
    user_role   = Column(String(50), nullable=True)              # board | investor | cfo | founder
    messages    = Column(JSON, default=list)                     # [{role, content, timestamp}]
    question_count = Column(Integer, default=0)
    entity_id   = Column(String(36), nullable=False)
    created_at  = Column(DateTime(timezone=True), default=now_utc)
    last_active = Column(DateTime(timezone=True), default=now_utc)


class DataSourceSync(Base):
    """Audit log of every connector sync attempt."""
    __tablename__ = "data_source_syncs"

    id              = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    source_id       = Column(String(100), nullable=False, index=True)
    status          = Column(SAEnum(SyncStatus), nullable=False)
    rows_ingested   = Column(Integer, default=0)
    rows_rejected   = Column(Integer, default=0)
    error_message   = Column(Text, nullable=True)
    period_start    = Column(DateTime(timezone=True), nullable=True)
    period_end      = Column(DateTime(timezone=True), nullable=True)
    entity_id       = Column(String(36), nullable=False)
    synced_at       = Column(DateTime(timezone=True), default=now_utc)
