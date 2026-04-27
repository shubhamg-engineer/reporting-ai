"""
Briefing Scheduler — APScheduler-based morning/night briefings + event-triggered.
Morning: 07:00 IST (01:30 UTC), Night: 21:00 IST (15:30 UTC).
"""
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import AsyncSessionLocal
from app.models.briefing import BriefingLog
from app.services.kpi_service import KPIService
from app.services.narrative_engine import narrative_engine
from app.schemas.narrative import NarrativeRequest
import logging

logger = logging.getLogger("briefing_scheduler")

scheduler = AsyncIOScheduler(timezone="UTC")

async def _run_briefing(trigger_type: str, persona: str = "CEO"):
    async with AsyncSessionLocal() as db:
        try:
            kpis = await KPIService.get_latest_kpis(db, limit=20)
            kpi_dicts = [{"metric_name": k.metric_name, "value": k.value, "unit": k.unit} for k in kpis]

            narrative = await narrative_engine.generate_narrative(
                NarrativeRequest(kpis=kpi_dicts, persona=persona, context=f"Automated {trigger_type} briefing")
            )

            log = BriefingLog(
                trigger_type=trigger_type,
                persona=persona,
                status="DELIVERED",
                report_json={
                    "headline": narrative.headline,
                    "summary": narrative.summary,
                    "confidence": narrative.confidence,
                }
            )
            db.add(log)
            await db.commit()
            logger.info(f"[BriefingScheduler] {trigger_type} briefing delivered for {persona}")
        except Exception as e:
            log = BriefingLog(trigger_type=trigger_type, persona=persona, status="FAILED", report_json={"error": str(e)})
            db.add(log)
            await db.commit()
            logger.error(f"[BriefingScheduler] Failed: {e}")

async def trigger_morning_briefing():
    await _run_briefing("SCHEDULED_MORNING", "CEO")

async def trigger_night_briefing():
    await _run_briefing("SCHEDULED_NIGHT", "CFO")

async def trigger_anomaly_briefing():
    await _run_briefing("ANOMALY", "CEO")

def start_scheduler():
    # Morning brief: 07:00 IST = 01:30 UTC
    scheduler.add_job(trigger_morning_briefing, CronTrigger(hour=1, minute=30), id="morning_brief", replace_existing=True)
    # Night brief: 21:00 IST = 15:30 UTC
    scheduler.add_job(trigger_night_briefing, CronTrigger(hour=15, minute=30), id="night_brief", replace_existing=True)
    scheduler.start()
    logger.info("[BriefingScheduler] Started — morning 07:00 IST, night 21:00 IST")

def stop_scheduler():
    if scheduler.running:
        scheduler.shutdown()

async def get_briefing_history(db: AsyncSession, limit: int = 20):
    from sqlalchemy.future import select
    from sqlalchemy import desc
    result = await db.execute(
        select(BriefingLog).order_by(desc(BriefingLog.delivered_at)).limit(limit)
    )
    return list(result.scalars().all())

async def manual_trigger(db: AsyncSession, persona: str = "CEO"):
    await _run_briefing("MANUAL", persona)
    from sqlalchemy.future import select
    from sqlalchemy import desc
    result = await db.execute(
        select(BriefingLog).order_by(desc(BriefingLog.delivered_at)).limit(1)
    )
    return result.scalar_one_or_none()
