"""
Scheduler — APScheduler Background Jobs
=========================================
Runs recurring compliance checks and regulatory polling.

LLM CONTEXT: Add new scheduled jobs here as async functions.
All jobs use asyncio-compatible scheduler (AsyncIOScheduler).
Job intervals are driven by settings so they're configurable per environment.
"""

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.cron import CronTrigger
import structlog

from app.core.config import settings

logger = structlog.get_logger(__name__)

scheduler = AsyncIOScheduler(timezone="Asia/Kolkata")


async def _run_deadline_check():
    """Scheduled: check all deadlines and dispatch alerts."""
    from app.modules.deadline_engine.engine import deadline_engine
    try:
        summary = await deadline_engine.run_check()
        logger.info("scheduler.deadline_check", **summary)
    except Exception as e:
        logger.error("scheduler.deadline_check_failed", error=str(e))


async def _refresh_health_score():
    """Scheduled: recompute and cache the compliance health score."""
    from app.modules.health_score.engine import health_score_engine
    try:
        score = await health_score_engine.compute_and_store()
        logger.info("scheduler.health_score_refreshed", score=score)
    except Exception as e:
        logger.error("scheduler.health_score_failed", error=str(e))


async def _poll_regulatory_sources():
    """Scheduled: fetch new regulatory notifications from SEBI, MCA, RBI, GST."""
    if not settings.ENABLE_REGULATORY_WATCHER:
        return
    from app.modules.regulatory_watcher.watcher import regulatory_watcher
    try:
        found = await regulatory_watcher.poll_all_sources()
        logger.info("scheduler.regulatory_poll", new_items=found)
    except Exception as e:
        logger.error("scheduler.regulatory_poll_failed", error=str(e))


# ── Register jobs ─────────────────────────────────────────────────────────────
scheduler.add_job(
    _run_deadline_check,
    trigger=IntervalTrigger(hours=settings.DEADLINE_CHECK_INTERVAL_HOURS),
    id="deadline_check",
    replace_existing=True,
    misfire_grace_time=3600,
)

scheduler.add_job(
    _refresh_health_score,
    trigger=IntervalTrigger(minutes=settings.HEALTH_SCORE_REFRESH_MINUTES),
    id="health_score_refresh",
    replace_existing=True,
)

scheduler.add_job(
    _poll_regulatory_sources,
    trigger=CronTrigger(hour="8,14,20", minute="0", timezone="Asia/Kolkata"),
    id="regulatory_poll",
    replace_existing=True,
)
