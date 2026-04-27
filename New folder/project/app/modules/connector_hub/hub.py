"""
Connector Hub — Source-Agnostic Ingestion Layer
================================================
Module: connector_hub
Responsibility: Abstract all data sources behind BaseConnector.
Adding a new source = write one class. Zero changes elsewhere.

LLM CONTEXT:
- BaseConnector defines the interface every connector must implement
- ConnectorHub manages the registry and orchestrates syncs
- NormalisedTransaction schema is defined in app/models/models.py
- After ingest, trigger kpi_engine recomputation via Celery task

CONNECTOR IMPLEMENTATIONS (one file each):
  connectors/csv_connector.py      → CSV / Excel file uploads
  connectors/bank_pdf_connector.py → Bank statement PDF parsing
  connectors/webhook_connector.py  → Push events from any ERP
  connectors/zoho_connector.py     → Zoho Books OAuth2 (Phase 2)
  connectors/tally_connector.py    → Tally XML export (Phase 2)
"""

import abc
from dataclasses import dataclass
from datetime import datetime, date, timezone
from decimal import Decimal
from typing import Optional

import pandas as pd
import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.models.models import NormalisedTransaction, DataSourceSync, SyncStatus

logger = structlog.get_logger(__name__)


# ── Normalised row — every connector outputs this shape ──────────────────────

@dataclass
class NormalisedRow:
    transaction_id: str
    date: datetime
    amount: Decimal                          # Signed: + = revenue, - = expense
    currency: str = "INR"
    category: str = "OPEX"                  # TransactionCategory enum value
    sub_category: Optional[str] = None
    department: Optional[str] = None
    revenue_stream: Optional[str] = None
    counterparty: Optional[str] = None
    reference: Optional[str] = None
    notes: Optional[str] = None


@dataclass
class ValidationResult:
    passed: bool
    row_count: int
    issues: list[str]
    null_rate: float                         # 0–1, proportion of null critical fields


@dataclass
class SyncResult:
    source_id: str
    rows_ingested: int
    rows_rejected: int
    status: SyncStatus
    error_message: Optional[str] = None


# ── Abstract base class ───────────────────────────────────────────────────────

class BaseConnector(abc.ABC):
    """
    Every data source connector must inherit from this class
    and implement all abstract methods.

    LLM CONTEXT: To add a new connector:
      1. Create app/modules/connector_hub/connectors/my_connector.py
      2. Class MyConnector(BaseConnector)
      3. Implement all 5 abstract methods
      4. Register in ConnectorHub.REGISTRY dict below
    """

    @property
    @abc.abstractmethod
    def source_id(self) -> str:
        """Unique string identifier: 'csv_upload', 'zoho_books_v1', etc."""

    @abc.abstractmethod
    async def fetch(
        self,
        entity_id: str,
        date_from: date,
        date_to: date,
    ) -> list[NormalisedRow]:
        """
        Pull transactions for the given entity and date range.
        Returns list of NormalisedRow — never raw source data.
        """

    @abc.abstractmethod
    def validate(self, rows: list[NormalisedRow]) -> ValidationResult:
        """
        Check the fetched rows for schema compliance.
        Called after fetch(), before write to DB.
        """

    @abc.abstractmethod
    async def health_check(self) -> bool:
        """Return True if source is reachable. Used by GET /connectors/{id}/health."""

    @abc.abstractmethod
    async def get_last_sync(self) -> Optional[datetime]:
        """Return timestamp of most recent successful sync, or None."""


# ── Connector Hub ──────────────────────────────────────────────────────────────

class ConnectorHub:
    """
    Manages connector registry and orchestrates data ingestion.
    Called by scheduler and by manual POST /connectors/{id}/sync.
    """

    # ── Register connectors here ──────────────────────────────────────────────
    # Import lazily to avoid circular deps. Add new connectors to this dict.
    REGISTRY: dict[str, type[BaseConnector]] = {}

    @classmethod
    def register(cls, connector_class: type[BaseConnector]) -> type[BaseConnector]:
        """Decorator to register a connector."""
        instance = connector_class()
        cls.REGISTRY[instance.source_id] = connector_class
        return connector_class

    @classmethod
    def get_connector(cls, source_id: str) -> Optional[BaseConnector]:
        klass = cls.REGISTRY.get(source_id)
        return klass() if klass else None

    @classmethod
    def list_connectors(cls) -> list[str]:
        return list(cls.REGISTRY.keys())

    async def sync(
        self,
        source_id: str,
        entity_id: str,
        date_from: date,
        date_to: date,
    ) -> SyncResult:
        """
        Full sync pipeline:
          1. Get connector
          2. Fetch rows
          3. Validate
          4. Write to DB (upsert on transaction_id)
          5. Log sync result
          6. Trigger KPI recomputation (async)
        """
        connector = self.get_connector(source_id)
        if not connector:
            return SyncResult(source_id, 0, 0, SyncStatus.FAILED,
                              f"Unknown connector: {source_id}")

        rows_ingested = 0
        rows_rejected = 0

        try:
            # 1. Fetch
            rows = await connector.fetch(entity_id, date_from, date_to)
            logger.info("connector.fetched", source=source_id, count=len(rows))

            # 2. Validate
            validation = connector.validate(rows)
            if not validation.passed:
                logger.warning("connector.validation_issues",
                               source=source_id, issues=validation.issues)

            # 3. Write
            async with AsyncSessionLocal() as db:
                for row in rows:
                    try:
                        await self._upsert_transaction(db, row, source_id, entity_id)
                        rows_ingested += 1
                    except Exception as e:
                        logger.error("connector.row_failed", error=str(e))
                        rows_rejected += 1
                await db.commit()

            # 4. Log sync
            status = SyncStatus.SUCCESS if rows_rejected == 0 else SyncStatus.PARTIAL
            await self._log_sync(source_id, entity_id, status, rows_ingested,
                                 rows_rejected, date_from, date_to)

            # 5. Trigger KPI recomputation
            await self._trigger_kpi_recompute(entity_id, date_from, date_to)

            return SyncResult(source_id, rows_ingested, rows_rejected, status)

        except Exception as e:
            logger.error("connector.sync_failed", source=source_id, error=str(e))
            await self._log_sync(source_id, entity_id, SyncStatus.FAILED, 0, 0,
                                 date_from, date_to, str(e))
            return SyncResult(source_id, 0, 0, SyncStatus.FAILED, str(e))

    async def _upsert_transaction(
        self,
        db: AsyncSession,
        row: NormalisedRow,
        source_id: str,
        entity_id: str,
    ) -> None:
        """Insert transaction — skip if transaction_id + source_id already exists."""
        stmt = select(NormalisedTransaction).where(
            NormalisedTransaction.transaction_id == row.transaction_id,
            NormalisedTransaction.source_id == source_id,
        )
        existing = (await db.execute(stmt)).scalar_one_or_none()
        if existing:
            return  # Idempotent — skip duplicates

        txn = NormalisedTransaction(
            transaction_id=row.transaction_id,
            date=row.date,
            amount=row.amount,
            currency=row.currency,
            category=row.category,
            sub_category=row.sub_category,
            department=row.department,
            revenue_stream=row.revenue_stream,
            counterparty=row.counterparty,
            reference=row.reference,
            notes=row.notes,
            source_id=source_id,
            entity_id=entity_id,
        )
        db.add(txn)

    async def _log_sync(
        self,
        source_id: str,
        entity_id: str,
        status: SyncStatus,
        ingested: int,
        rejected: int,
        date_from: date,
        date_to: date,
        error: Optional[str] = None,
    ) -> None:
        async with AsyncSessionLocal() as db:
            sync_log = DataSourceSync(
                source_id=source_id,
                status=status,
                rows_ingested=ingested,
                rows_rejected=rejected,
                error_message=error,
                period_start=datetime.combine(date_from, datetime.min.time()).replace(tzinfo=timezone.utc),
                period_end=datetime.combine(date_to, datetime.min.time()).replace(tzinfo=timezone.utc),
                entity_id=entity_id,
            )
            db.add(sync_log)
            await db.commit()

    async def _trigger_kpi_recompute(
        self, entity_id: str, date_from: date, date_to: date
    ) -> None:
        """Trigger async KPI recomputation via Celery (stub — implement in Phase 2)."""
        # from app.tasks.kpi_tasks import recompute_kpis
        # recompute_kpis.delay(entity_id, str(date_from), str(date_to))
        logger.info("connector.kpi_recompute_triggered",
                    entity_id=entity_id, from_=str(date_from), to=str(date_to))


# ── Singleton ─────────────────────────────────────────────────────────────────
connector_hub = ConnectorHub()
