from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import desc
from app.models.anomaly import AnomalyAlert
from app.models.kpi import KPISnapshot
from app.schemas.anomaly import AnomalyCreate
from datetime import datetime, timezone

class AnomalyDetector:
    @staticmethod
    async def create_alert(db: AsyncSession, alert: AnomalyCreate):
        db_alert = AnomalyAlert(**alert.model_dump())
        db.add(db_alert)
        await db.commit()
        await db.refresh(db_alert)
        return db_alert

    @staticmethod
    async def get_active_alerts(db: AsyncSession, limit: int = 50):
        result = await db.execute(
            select(AnomalyAlert)
            .filter(AnomalyAlert.resolved == False)
            .order_by(desc(AnomalyAlert.detected_at))
            .limit(limit)
        )
        return list(result.scalars().all())

    @staticmethod
    async def get_history(db: AsyncSession, limit: int = 50):
        result = await db.execute(
            select(AnomalyAlert)
            .filter(AnomalyAlert.resolved == True)
            .order_by(desc(AnomalyAlert.resolved_at))
            .limit(limit)
        )
        return list(result.scalars().all())

    @staticmethod
    async def resolve_alert(db: AsyncSession, alert_id: int):
        result = await db.execute(select(AnomalyAlert).filter(AnomalyAlert.id == alert_id))
        alert = result.scalar_one_or_none()
        if alert and not alert.resolved:
            alert.resolved = True
            alert.resolved_at = datetime.now(timezone.utc)
            await db.commit()
            await db.refresh(alert)
        return alert

    @staticmethod
    async def run_detection_cycle(db: AsyncSession):
        # Mock detection logic for Phase 2 demo
        # If runway < 6 months, fire critical. If Churn > 1%, fire high.
        # We'll just generate a mock active alert if none exist to populate the dashboard.
        result = await db.execute(select(AnomalyAlert).limit(1))
        if not result.scalar_one_or_none():
            await AnomalyDetector.create_alert(db, AnomalyCreate(
                metric_name="EMEA Churn",
                severity="HIGH",
                description="Customer churn in the EMEA region spiked to 2.1%, exceeding the 1.5% threshold."
            ))
            await AnomalyDetector.create_alert(db, AnomalyCreate(
                metric_name="Marketing CAC",
                severity="MEDIUM",
                description="CAC increased by 8% WoW on LinkedIn ad spend."
            ))
