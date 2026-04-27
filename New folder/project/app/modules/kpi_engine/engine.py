"""
KPI Computation Engine
========================
Module: kpi_engine
Responsibility: Compute all KPIs from NormalisedTransaction data.
All calculations happen in Pandas — never in the LLM.

LLM CONTEXT:
- kpi_engine.compute_all(entity_id, period) → dict of KPI values
- Results written to KPISnapshot (TimescaleDB hypertable)
- Budget variance computed if BudgetEntry exists for the period
- All 16 KPIs defined in this file — add new ones here
- Groq reads KPI values; it never computes them

KPI CATALOGUE:
  revenue, cogs, gross_profit, gross_margin_pct, ebitda, net_profit,
  gross_burn, net_burn, runway_months, cac, ltv, ltv_cac_ratio,
  payback_period_months, mom_revenue_growth_pct, opex_by_dept, revenue_by_stream
"""

from dataclasses import dataclass
from datetime import datetime, date, timedelta, timezone
from decimal import Decimal
from typing import Optional

import pandas as pd
import numpy as np
import structlog
from sqlalchemy import select, and_, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.models.models import (
    NormalisedTransaction, TransactionCategory,
    KPISnapshot, BudgetEntry, PeriodType,
)

logger = structlog.get_logger(__name__)


@dataclass
class KPIResult:
    name: str
    value: float
    period_start: datetime
    period_end: datetime
    period_type: PeriodType
    budget_value: Optional[float] = None
    variance_abs: Optional[float] = None
    variance_pct: Optional[float] = None


class KPIEngine:
    """
    Computes all financial KPIs for a given entity and period.
    Reads from normalised_transactions. Writes to kpi_snapshots.
    """

    async def compute_all(
        self,
        entity_id: str,
        period_start: datetime,
        period_end: datetime,
        period_type: PeriodType = PeriodType.MONTHLY,
        cash_balance: Optional[float] = None,          # Injected from treasury if available
        new_customers: Optional[int] = None,            # For CAC computation
        total_customers: Optional[int] = None,          # For LTV computation
        arpu: Optional[float] = None,                   # Average Revenue Per User
        churn_rate: Optional[float] = None,             # Monthly churn rate (0-1)
    ) -> dict[str, float]:
        """
        Main entry point. Compute all KPIs for the period.
        Returns dict: kpi_name → value.
        Also writes snapshots to DB.
        """
        async with AsyncSessionLocal() as db:
            df = await self._fetch_transactions(db, entity_id, period_start, period_end)
            prev_df = await self._fetch_transactions(
                db, entity_id,
                period_start - timedelta(days=31),
                period_start - timedelta(days=1),
            )
            budgets = await self._fetch_budgets(db, entity_id, period_start, period_end)

        kpis = {}

        # ── Core P&L metrics ────────────────────────────────────────────────
        revenue        = self._sum_category(df, TransactionCategory.REVENUE)
        cogs           = abs(self._sum_category(df, TransactionCategory.COGS))
        opex           = abs(self._sum_category(df, TransactionCategory.OPEX))
        gross_profit   = revenue - cogs
        ebitda         = gross_profit - opex
        tax            = abs(self._sum_category(df, TransactionCategory.TAX))
        net_profit     = ebitda - tax

        kpis["revenue"]           = revenue
        kpis["cogs"]              = cogs
        kpis["gross_profit"]      = gross_profit
        kpis["gross_margin_pct"]  = (gross_profit / revenue * 100) if revenue > 0 else 0.0
        kpis["opex"]              = opex
        kpis["ebitda"]            = ebitda
        kpis["net_profit"]        = net_profit

        # ── Burn & runway ────────────────────────────────────────────────────
        gross_burn = cogs + opex
        net_burn   = max(0, gross_burn - revenue)
        kpis["gross_burn"] = gross_burn
        kpis["net_burn"]   = net_burn
        kpis["runway_months"] = (
            round(cash_balance / net_burn, 1) if (cash_balance and net_burn > 0) else 0.0
        )

        # ── MoM growth ────────────────────────────────────────────────────────
        prev_revenue = self._sum_category(prev_df, TransactionCategory.REVENUE)
        kpis["mom_revenue_growth_pct"] = (
            ((revenue - prev_revenue) / prev_revenue * 100)
            if prev_revenue > 0 else 0.0
        )

        # ── Unit economics (requires CRM data injected as params) ────────────
        acquisition_spend = self._sum_sub_category(df, "Marketing") + self._sum_sub_category(df, "Sales")
        if new_customers and new_customers > 0:
            cac = abs(acquisition_spend) / new_customers
            kpis["cac"] = cac
        else:
            cac = None
            kpis["cac"] = 0.0

        if arpu and churn_rate and churn_rate > 0:
            gm_pct = kpis["gross_margin_pct"] / 100
            ltv = arpu * gm_pct * (1 / churn_rate)
            kpis["ltv"] = ltv
            kpis["ltv_cac_ratio"] = (ltv / cac) if cac and cac > 0 else 0.0
            kpis["payback_period_months"] = (cac / (arpu * gm_pct)) if (cac and arpu and gm_pct > 0) else 0.0
        else:
            kpis["ltv"] = 0.0
            kpis["ltv_cac_ratio"] = 0.0
            kpis["payback_period_months"] = 0.0

        # ── Breakdown KPIs (stored as JSON in KPISnapshot) ───────────────────
        kpis["opex_by_dept"]       = self._breakdown_by_dept(df)
        kpis["revenue_by_stream"]  = self._breakdown_by_stream(df)

        # ── Budget variance ───────────────────────────────────────────────────
        # (computed per KPI when writing snapshots below)

        # ── Write to DB ───────────────────────────────────────────────────────
        await self._write_snapshots(kpis, budgets, entity_id, period_start, period_end, period_type)

        logger.info("kpi_engine.computed",
                    entity=entity_id,
                    period=period_start.date().isoformat(),
                    revenue=round(revenue, 2),
                    net_burn=round(net_burn, 2))
        return kpis

    # ── Helpers ───────────────────────────────────────────────────────────────

    async def _fetch_transactions(
        self, db: AsyncSession, entity_id: str, start: datetime, end: datetime
    ) -> pd.DataFrame:
        stmt = select(NormalisedTransaction).where(
            and_(
                NormalisedTransaction.entity_id == entity_id,
                NormalisedTransaction.date >= start,
                NormalisedTransaction.date <= end,
            )
        )
        result = await db.execute(stmt)
        rows = result.scalars().all()
        if not rows:
            return pd.DataFrame(columns=["amount", "category", "sub_category", "department", "revenue_stream"])
        return pd.DataFrame([{
            "amount":         float(r.amount),
            "category":       r.category,
            "sub_category":   r.sub_category or "",
            "department":     r.department or "Other",
            "revenue_stream": r.revenue_stream or "Other",
        } for r in rows])

    async def _fetch_budgets(
        self, db: AsyncSession, entity_id: str, start: datetime, end: datetime
    ) -> dict[str, float]:
        stmt = select(BudgetEntry).where(
            and_(
                BudgetEntry.entity_id == entity_id,
                BudgetEntry.period_start >= start,
                BudgetEntry.period_end <= end,
            )
        )
        result = await db.execute(stmt)
        return {b.kpi_name: b.value for b in result.scalars().all()}

    def _sum_category(self, df: pd.DataFrame, category: TransactionCategory) -> float:
        if df.empty:
            return 0.0
        mask = df["category"] == category.value
        return float(df.loc[mask, "amount"].sum()) if mask.any() else 0.0

    def _sum_sub_category(self, df: pd.DataFrame, sub_category: str) -> float:
        if df.empty:
            return 0.0
        mask = df["sub_category"].str.lower() == sub_category.lower()
        return float(df.loc[mask, "amount"].sum()) if mask.any() else 0.0

    def _breakdown_by_dept(self, df: pd.DataFrame) -> dict[str, float]:
        if df.empty:
            return {}
        opex_df = df[df["category"] == TransactionCategory.OPEX.value]
        if opex_df.empty:
            return {}
        grouped = opex_df.groupby("department")["amount"].sum()
        return {dept: abs(float(val)) for dept, val in grouped.items()}

    def _breakdown_by_stream(self, df: pd.DataFrame) -> dict[str, float]:
        if df.empty:
            return {}
        rev_df = df[df["category"] == TransactionCategory.REVENUE.value]
        if rev_df.empty:
            return {}
        grouped = rev_df.groupby("revenue_stream")["amount"].sum()
        return {stream: float(val) for stream, val in grouped.items()}

    async def _write_snapshots(
        self,
        kpis: dict,
        budgets: dict,
        entity_id: str,
        period_start: datetime,
        period_end: datetime,
        period_type: PeriodType,
    ) -> None:
        """Write KPI values to TimescaleDB. Skip breakdown dicts."""
        scalar_kpis = {k: v for k, v in kpis.items() if isinstance(v, (int, float))}

        async with AsyncSessionLocal() as db:
            for kpi_name, value in scalar_kpis.items():
                budget = budgets.get(kpi_name)
                variance_abs = (value - budget) if budget is not None else None
                variance_pct = ((value - budget) / budget * 100) if (budget and budget != 0) else None

                snapshot = KPISnapshot(
                    kpi_name=kpi_name,
                    value=value,
                    period_start=period_start,
                    period_end=period_end,
                    period_type=period_type,
                    budget_value=budget,
                    variance_abs=variance_abs,
                    variance_pct=variance_pct,
                    entity_id=entity_id,
                )
                db.add(snapshot)
            await db.commit()

    async def get_kpi_history(
        self,
        entity_id: str,
        kpi_name: str,
        months: int = 12,
        period_type: PeriodType = PeriodType.MONTHLY,
    ) -> list[dict]:
        """Return time-series of a KPI for the past N months."""
        cutoff = datetime.now(timezone.utc) - timedelta(days=months * 31)
        async with AsyncSessionLocal() as db:
            stmt = select(KPISnapshot).where(
                and_(
                    KPISnapshot.entity_id == entity_id,
                    KPISnapshot.kpi_name == kpi_name,
                    KPISnapshot.period_type == period_type,
                    KPISnapshot.period_start >= cutoff,
                )
            ).order_by(KPISnapshot.period_start)
            result = await db.execute(stmt)
            return [
                {
                    "period": s.period_start.date().isoformat(),
                    "value": round(s.value, 4),
                    "budget": s.budget_value,
                    "variance_pct": round(s.variance_pct, 2) if s.variance_pct else None,
                }
                for s in result.scalars().all()
            ]

    async def get_dashboard_snapshot(self, entity_id: str) -> dict:
        """
        Return all KPI tiles for the MIS dashboard — most recent values.
        Cached by the calling router for 60 minutes.
        """
        from sqlalchemy import desc
        latest_month = datetime.now(timezone.utc).replace(day=1, hour=0, minute=0, second=0)

        async with AsyncSessionLocal() as db:
            stmt = select(KPISnapshot).where(
                and_(
                    KPISnapshot.entity_id == entity_id,
                    KPISnapshot.period_type == PeriodType.MONTHLY,
                    KPISnapshot.period_start >= latest_month - timedelta(days=60),
                )
            ).order_by(desc(KPISnapshot.period_start))
            result = await db.execute(stmt)
            snapshots = result.scalars().all()

        # Group by KPI name — take the most recent
        latest: dict[str, KPISnapshot] = {}
        for s in snapshots:
            if s.kpi_name not in latest:
                latest[s.kpi_name] = s

        return {
            name: {
                "value": round(snap.value, 2),
                "budget": snap.budget_value,
                "variance_pct": round(snap.variance_pct, 1) if snap.variance_pct else None,
                "rag": self._rag_status(snap),
                "period": snap.period_start.strftime("%b %Y"),
            }
            for name, snap in latest.items()
        }

    def _rag_status(self, snap: KPISnapshot) -> str:
        """RED / AMBER / GREEN based on budget variance."""
        if snap.variance_pct is None:
            return "GRAY"
        if snap.variance_pct >= -5:
            return "GREEN"
        if snap.variance_pct >= -15:
            return "AMBER"
        return "RED"


# ── Singleton ─────────────────────────────────────────────────────────────────
kpi_engine = KPIEngine()
