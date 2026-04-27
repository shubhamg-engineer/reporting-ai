from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import desc, asc
from app.models.kpi import KPISnapshot
from app.schemas.kpi import KPISnapshotCreate
from typing import List
from datetime import datetime, timedelta, timezone

class KPIService:
    @staticmethod
    async def ingest_kpi(db: AsyncSession, kpi_data: KPISnapshotCreate) -> KPISnapshot:
        db_kpi = KPISnapshot(**kpi_data.model_dump())
        db.add(db_kpi)
        await db.commit()
        await db.refresh(db_kpi)
        return db_kpi

    @staticmethod
    async def get_latest_kpis(db: AsyncSession, limit: int = 100) -> List[KPISnapshot]:
        result = await db.execute(
            select(KPISnapshot).order_by(desc(KPISnapshot.timestamp)).limit(limit)
        )
        return list(result.scalars().all())

    @staticmethod
    async def get_kpi_history(db: AsyncSession, metric_name: str, limit: int = 30) -> List[KPISnapshot]:
        result = await db.execute(
            select(KPISnapshot)
            .filter(KPISnapshot.metric_name == metric_name)
            .order_by(desc(KPISnapshot.timestamp))
            .limit(limit)
        )
        return list(result.scalars().all())

    @staticmethod
    async def get_department_kpis(db: AsyncSession, dept: str, limit: int = 100) -> List[KPISnapshot]:
        result = await db.execute(
            select(KPISnapshot)
            .filter(KPISnapshot.department == dept)
            .order_by(desc(KPISnapshot.timestamp))
            .limit(limit)
        )
        return list(result.scalars().all())

    @staticmethod
    async def get_budget_vs_actual(db: AsyncSession) -> List[KPISnapshot]:
        """Return the latest snapshot per metric where vs_budget is not null."""
        result = await db.execute(
            select(KPISnapshot)
            .filter(KPISnapshot.vs_budget.isnot(None))
            .order_by(desc(KPISnapshot.timestamp))
            .limit(200)
        )
        rows = result.scalars().all()
        # Deduplicate: one latest record per (metric_name, department)
        seen = {}
        for r in rows:
            key = (r.metric_name, r.department)
            if key not in seen:
                seen[key] = r
        return list(seen.values())

    @staticmethod
    async def refresh_kpis(db: AsyncSession):
        """Pull fresh data from all integration sources and ingest new snapshots."""
        from app.services.integration_adapter import pull_all_sources
        from app.schemas.kpi import KPISnapshotCreate
        import random

        data = await pull_all_sources()
        now = datetime.now(timezone.utc)
        period = now.strftime("%Y-%m")

        erp = data["erp"]
        crm = data["crm"]
        analytics = data["analytics"]
        dw = data["data_warehouse"]

        new_snaps = [
            KPISnapshotCreate(metric_name="Revenue",         value=erp["revenue"],                unit="USD",    period=period, source="ERP",       department="Company-wide", confidence=0.97),
            KPISnapshotCreate(metric_name="Expenses",        value=erp["expenses"],               unit="USD",    period=period, source="ERP",       department="Company-wide", confidence=0.97),
            KPISnapshotCreate(metric_name="Net Profit",      value=erp["revenue"]-erp["expenses"],unit="USD",    period=period, source="ERP",       department="Company-wide", confidence=0.95),
            KPISnapshotCreate(metric_name="Cash Position",   value=erp["cash_position"],          unit="USD",    period=period, source="Treasury",  department="Company-wide", confidence=0.99),
            KPISnapshotCreate(metric_name="Gross Margin",    value=erp["gross_margin_pct"],       unit="%",      period=period, source="ERP",       department="Company-wide", confidence=0.96),
            KPISnapshotCreate(metric_name="EBITDA",          value=erp["ebitda"],                 unit="USD",    period=period, source="ERP",       department="Company-wide", confidence=0.95),
            KPISnapshotCreate(metric_name="Burn Rate",       value=erp["burn_rate_monthly"],      unit="USD",    period=period, source="Finance",   department="Company-wide", confidence=0.98),
            KPISnapshotCreate(metric_name="CAC",             value=crm["cac"],                    unit="USD",    period=period, source="CRM",       department="Company-wide", confidence=0.93),
            KPISnapshotCreate(metric_name="LTV",             value=crm["ltv"],                    unit="USD",    period=period, source="CRM",       department="Company-wide", confidence=0.93),
            KPISnapshotCreate(metric_name="LTV_CAC_Ratio",  value=crm["ltv_cac_ratio"],          unit="x",      period=period, source="CRM",       department="Company-wide", confidence=0.92),
            KPISnapshotCreate(metric_name="Churn Rate",      value=crm["churn_rate_pct"],         unit="%",      period=period, source="CRM",       department="Company-wide", confidence=0.91),
            KPISnapshotCreate(metric_name="Conversion Rate", value=analytics["conversion_rate_pct"],unit="%",   period=period, source="Analytics", department="Company-wide", confidence=0.90),
            KPISnapshotCreate(metric_name="MoM Growth",      value=dw["mom_growth_pct"],          unit="%",      period=period, source="Data Warehouse", department="Company-wide", confidence=0.88),
            KPISnapshotCreate(metric_name="YoY Growth",      value=dw["yoy_growth_pct"],          unit="%",      period=period, source="Data Warehouse", department="Company-wide", confidence=0.88),
            KPISnapshotCreate(metric_name="Runway",          value=dw["runway_months"],           unit="Months", period=period, source="Treasury",  department="Company-wide", confidence=0.95),
            # Dept
            KPISnapshotCreate(metric_name="Marketing Spend", value=erp["department_spend"]["Marketing"],  unit="USD", period=period, source="ERP", department="Marketing",  confidence=0.97),
            KPISnapshotCreate(metric_name="Sales Spend",     value=erp["department_spend"]["Sales"],      unit="USD", period=period, source="ERP", department="Sales",      confidence=0.97),
            KPISnapshotCreate(metric_name="Operations Cost", value=erp["department_spend"]["Operations"], unit="USD", period=period, source="ERP", department="Operations", confidence=0.97),
            KPISnapshotCreate(metric_name="Marketing CAC",   value=crm["cpl"],                    unit="USD",    period=period, source="CRM",       department="Marketing",  confidence=0.91),
            KPISnapshotCreate(metric_name="Leads Generated", value=crm["leads_generated"],        unit="Count",  period=period, source="Analytics", department="Marketing",  confidence=0.89),
            KPISnapshotCreate(metric_name="Deals Closed",    value=crm["deals_closed"],           unit="Count",  period=period, source="CRM",       department="Sales",      confidence=0.92),
            KPISnapshotCreate(metric_name="Pipeline Value",  value=crm["pipeline_value"],         unit="USD",    period=period, source="CRM",       department="Sales",      confidence=0.90),
        ]

        for snap in new_snaps:
            await KPIService.ingest_kpi(db, snap)
