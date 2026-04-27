"""
CSV / Excel Connector
======================
Handles one-time file uploads. Supports flexible column mapping via config.

LLM CONTEXT:
Column mapping config (JSON) maps source column names to NormalisedRow fields.
If no mapping provided, uses default column name detection heuristics.

Example mapping config:
{
  "date": "Transaction Date",
  "amount": "Net Amount",
  "category": "Ledger Type",
  "department": "Cost Centre",
  "notes": "Narration"
}
"""

import hashlib
import io
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Optional

import pandas as pd
import structlog

from app.modules.connector_hub.hub import BaseConnector, NormalisedRow, ValidationResult, ConnectorHub

logger = structlog.get_logger(__name__)


# ── Default column name heuristics ───────────────────────────────────────────
DATE_COLUMNS     = ["date", "transaction date", "txn date", "posting date", "value date"]
AMOUNT_COLUMNS   = ["amount", "net amount", "debit/credit", "value", "txn amount"]
CATEGORY_COLUMNS = ["category", "ledger type", "account type", "type"]
DEPARTMENT_COL   = ["department", "cost centre", "cost center", "division"]
NOTES_COLUMNS    = ["notes", "narration", "description", "remarks", "particulars"]

CATEGORY_KEYWORDS = {
    "REVENUE":  ["revenue", "income", "sales", "receipts", "fee", "service income"],
    "COGS":     ["cogs", "cost of goods", "direct cost", "purchase"],
    "OPEX":     ["salary", "rent", "utility", "marketing", "travel", "admin", "opex"],
    "CAPEX":    ["capex", "asset", "equipment", "furniture", "computer"],
    "TAX":      ["gst", "tds", "income tax", "tax paid"],
    "TRANSFER": ["transfer", "internal"],
}


@ConnectorHub.register
class CSVConnector(BaseConnector):

    @property
    def source_id(self) -> str:
        return "csv_upload"

    async def fetch(
        self,
        entity_id: str,
        date_from: date,
        date_to: date,
        file_content: bytes = b"",
        filename: str = "",
        column_mapping: dict | None = None,
    ) -> list[NormalisedRow]:
        """
        Parse uploaded CSV or Excel file.
        file_content is passed directly (not fetched from a URL).
        """
        df = self._parse_file(file_content, filename)
        if df is None or df.empty:
            return []

        col_map = column_mapping or self._auto_detect_columns(df)
        return self._normalise(df, col_map, entity_id, date_from, date_to)

    def _parse_file(self, content: bytes, filename: str) -> Optional[pd.DataFrame]:
        ext = filename.lower().split(".")[-1] if "." in filename else "csv"
        try:
            if ext in ("xlsx", "xls"):
                return pd.read_excel(io.BytesIO(content), dtype=str)
            return pd.read_csv(io.BytesIO(content), dtype=str)
        except Exception as e:
            logger.error("csv_connector.parse_failed", filename=filename, error=str(e))
            return None

    def _auto_detect_columns(self, df: pd.DataFrame) -> dict:
        """Map standard field names to actual DataFrame column names."""
        cols_lower = {c.lower().strip(): c for c in df.columns}
        mapping = {}
        for field, candidates in [
            ("date", DATE_COLUMNS), ("amount", AMOUNT_COLUMNS),
            ("category", CATEGORY_COLUMNS), ("department", DEPARTMENT_COL),
            ("notes", NOTES_COLUMNS),
        ]:
            for candidate in candidates:
                if candidate.lower() in cols_lower:
                    mapping[field] = cols_lower[candidate.lower()]
                    break
        return mapping

    def _normalise(
        self,
        df: pd.DataFrame,
        col_map: dict,
        entity_id: str,
        date_from: date,
        date_to: date,
    ) -> list[NormalisedRow]:
        rows = []
        for idx, raw in df.iterrows():
            try:
                row_date = self._parse_date(raw.get(col_map.get("date", ""), ""))
                if not row_date:
                    continue
                if not (date_from <= row_date.date() <= date_to):
                    continue

                amount_str = str(raw.get(col_map.get("amount", ""), "0")).replace(",", "").strip()
                amount = Decimal(amount_str) if amount_str else Decimal("0")

                category_raw = str(raw.get(col_map.get("category", ""), "")).lower()
                category = self._classify_category(category_raw)

                # Generate deterministic transaction_id from row content
                row_hash = hashlib.md5(
                    f"{entity_id}{row_date}{amount}{raw.get(col_map.get('notes',''), '')}".encode()
                ).hexdigest()

                rows.append(NormalisedRow(
                    transaction_id=f"csv_{row_hash}",
                    date=row_date,
                    amount=amount,
                    category=category,
                    department=raw.get(col_map.get("department", ""), None),
                    notes=raw.get(col_map.get("notes", ""), None),
                ))
            except Exception as e:
                logger.warning("csv_connector.row_skip", idx=idx, error=str(e))
        return rows

    def _parse_date(self, raw: str) -> Optional[datetime]:
        for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%m/%d/%Y", "%d %b %Y", "%d-%b-%y"):
            try:
                dt = datetime.strptime(raw.strip(), fmt)
                return dt.replace(tzinfo=timezone.utc)
            except ValueError:
                continue
        return None

    def _classify_category(self, raw: str) -> str:
        for cat, keywords in CATEGORY_KEYWORDS.items():
            if any(kw in raw for kw in keywords):
                return cat
        return "OPEX"  # Default

    def validate(self, rows: list[NormalisedRow]) -> ValidationResult:
        if not rows:
            return ValidationResult(False, 0, ["No rows parsed"], 1.0)
        null_dates  = sum(1 for r in rows if not r.date)
        null_amounts = sum(1 for r in rows if r.amount == 0)
        issues = []
        if null_dates > 0:
            issues.append(f"{null_dates} rows have missing dates")
        if null_amounts / len(rows) > 0.1:
            issues.append(f"{null_amounts} rows have zero amounts (>{10}%)")
        null_rate = null_dates / len(rows)
        return ValidationResult(len(issues) == 0, len(rows), issues, null_rate)

    async def health_check(self) -> bool:
        return True  # CSV connector is always available

    async def get_last_sync(self) -> Optional[datetime]:
        from app.core.database import AsyncSessionLocal
        from app.models.models import DataSourceSync, SyncStatus
        from sqlalchemy import select, desc
        async with AsyncSessionLocal() as db:
            stmt = select(DataSourceSync).where(
                DataSourceSync.source_id == self.source_id,
                DataSourceSync.status == SyncStatus.SUCCESS,
            ).order_by(desc(DataSourceSync.synced_at)).limit(1)
            result = await db.execute(stmt)
            sync = result.scalar_one_or_none()
            return sync.synced_at if sync else None
