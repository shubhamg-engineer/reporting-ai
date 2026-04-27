"""
Anomaly Detection Engine
=========================
Module: anomaly_engine
Responsibility: Self-calibrating statistical anomaly detection.
Zero configuration — learns Alphabet's normal ranges automatically.

LLM CONTEXT — ALGORITHM:
  1. For each KPI, fetch last 12 months of KPISnapshot history
  2. Compute rolling mean (μ) and std dev (σ) — minimum 8 data points
  3. Compare current period value to baseline
  4. If |value - μ| > threshold × σ → flag as anomaly
  5. Call Groq to generate plain-English explanation
  6. Deduplicate: same KPI not re-flagged within 72 hours
  7. Store in DB + send alert if CRITICAL

SIGMA THRESHOLDS (from settings):
  WATCH:    ≥ 1.5σ
  ALERT:    ≥ 2.0σ
  CRITICAL: ≥ 3.0σ
"""

from datetime import datetime, timedelta, timezone
from typing import Optional

import numpy as np
import structlog
from sqlalchemy import select, and_, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.core.redis_client import memory_service
from app.core.config import settings
from app.models.models import KPISnapshot, Anomaly, AnomalySeverity, AnomalyDirection, PeriodType

logger = structlog.get_logger(__name__)

# KPIs where ABOVE baseline is a problem (costs, burn, CAC)
ABOVE_IS_BAD  = {"cogs", "opex", "gross_burn", "net_burn", "cac", "payback_period_months"}
# KPIs where BELOW baseline is a problem (revenue, margins, LTV)
BELOW_IS_BAD  = {"revenue", "gross_profit", "gross_margin_pct", "ebitda",
                  "net_profit", "ltv", "ltv_cac_ratio", "mom_revenue_growth_pct"}


class AnomalyEngine:

    async def run_detection(self, entity_id: str) -> list[dict]:
        """
        Run anomaly detection for all KPIs for an entity.
        Returns list of newly created anomaly dicts.
        """
        detected = []
        kpi_names = list(ABOVE_IS_BAD | BELOW_IS_BAD)

        async with AsyncSessionLocal() as db:
            for kpi_name in kpi_names:
                try:
                    anomaly = await self._detect_kpi(db, entity_id, kpi_name)
                    if anomaly:
                        detected.append(anomaly)
                except Exception as e:
                    logger.error("anomaly_engine.kpi_failed",
                                 kpi=kpi_name, entity=entity_id, error=str(e))

        logger.info("anomaly_engine.run_complete",
                    entity=entity_id, detected=len(detected))
        return detected

    async def _detect_kpi(
        self, db: AsyncSession, entity_id: str, kpi_name: str
    ) -> Optional[dict]:
        """Check a single KPI for anomalies. Returns anomaly dict or None."""

        # Fetch history — last 12 months
        history = await self._get_history(db, entity_id, kpi_name, months=12)
        if len(history) < settings.ANOMALY_MIN_DATA_POINTS:
            return None  # Not enough data to establish baseline

        values = np.array([h["value"] for h in history])
        current = values[-1]
        baseline = values[:-1]       # All history except most recent

        mu  = float(np.mean(baseline))
        std = float(np.std(baseline))

        if std == 0:
            return None  # No variance — skip (flat metrics)

        sigma_score = abs(current - mu) / std
        direction = AnomalyDirection.ABOVE_BASELINE if current > mu else AnomalyDirection.BELOW_BASELINE

        # Check severity threshold
        severity = self._sigma_to_severity(sigma_score)
        if severity is None:
            return None  # Below detection threshold

        # Dedup check — was this same anomaly flagged recently?
        dedup_key = f"anomaly_dedup:{entity_id}:{kpi_name}:{direction.value}"
        if await memory_service.has_recent_alert("system", dedup_key,
                                                   hours=settings.ANOMALY_DEDUP_HOURS):
            return None

        # Get current period dates
        current_snapshot = history[-1]
        period_start = datetime.fromisoformat(current_snapshot["period_start"])
        period_end   = datetime.fromisoformat(current_snapshot["period_end"])

        # Generate Groq explanation
        from app.modules.narrative_engine.engine import narrative_engine
        anomaly_data = {
            "kpi_name": kpi_name,
            "current_value": round(current, 2),
            "baseline_mean": round(mu, 2),
            "baseline_std": round(std, 2),
            "sigma_score": round(sigma_score, 2),
            "direction": direction.value,
            "severity": severity.value,
            "period": current_snapshot.get("period", ""),
            "kpi_is_bad_when": "above baseline" if kpi_name in ABOVE_IS_BAD else "below baseline",
        }
        explanation = await narrative_engine.generate_anomaly_narrative(anomaly_data, entity_id)

        # Persist
        anomaly_record = Anomaly(
            kpi_name=kpi_name,
            detected_value=current,
            baseline_mean=mu,
            baseline_std=std,
            sigma_score=sigma_score,
            severity=severity,
            direction=direction,
            period_start=period_start,
            period_end=period_end,
            headline=explanation.get("headline"),
            explanation=explanation.get("explanation"),
            likely_causes=explanation.get("likely_causes", []),
            recommended_action=explanation.get("recommended_action"),
            urgency=explanation.get("urgency", "MONITOR"),
            entity_id=entity_id,
        )
        db.add(anomaly_record)
        await db.commit()
        await db.refresh(anomaly_record)

        # Mark as sent to prevent re-flagging
        await memory_service.mark_alert_sent("system", dedup_key,
                                              hours=settings.ANOMALY_DEDUP_HOURS)

        # Alert if CRITICAL
        if severity == AnomalySeverity.CRITICAL:
            from app.services.notification_service import notification_service
            await notification_service.send_anomaly_alert(anomaly_record)

        result = {
            "id": anomaly_record.id,
            "kpi_name": kpi_name,
            "severity": severity.value,
            "sigma_score": round(sigma_score, 2),
            "direction": direction.value,
            "headline": explanation.get("headline"),
            "recommended_action": explanation.get("recommended_action"),
            "urgency": explanation.get("urgency"),
        }
        logger.info("anomaly_engine.flagged", **result)
        return result

    async def _get_history(
        self, db: AsyncSession, entity_id: str, kpi_name: str, months: int
    ) -> list[dict]:
        cutoff = datetime.now(timezone.utc) - timedelta(days=months * 31)
        stmt = select(KPISnapshot).where(
            and_(
                KPISnapshot.entity_id == entity_id,
                KPISnapshot.kpi_name == kpi_name,
                KPISnapshot.period_type == PeriodType.MONTHLY,
                KPISnapshot.period_start >= cutoff,
            )
        ).order_by(KPISnapshot.period_start)
        result = await db.execute(stmt)
        return [
            {
                "value": s.value,
                "period_start": s.period_start.isoformat(),
                "period_end": s.period_end.isoformat(),
                "period": s.period_start.strftime("%b %Y"),
            }
            for s in result.scalars().all()
        ]

    def _sigma_to_severity(self, sigma: float) -> Optional[AnomalySeverity]:
        if sigma >= settings.ANOMALY_SIGMA_CRITICAL:
            return AnomalySeverity.CRITICAL
        if sigma >= settings.ANOMALY_SIGMA_ALERT:
            return AnomalySeverity.ALERT
        if sigma >= settings.ANOMALY_SIGMA_WATCH:
            return AnomalySeverity.WATCH
        return None

    async def get_active_anomalies(
        self, entity_id: str, min_severity: AnomalySeverity = AnomalySeverity.WATCH
    ) -> list[dict]:
        """Return unacknowledged anomalies for the dashboard."""
        severity_order = {AnomalySeverity.WATCH: 0, AnomalySeverity.ALERT: 1, AnomalySeverity.CRITICAL: 2}
        min_level = severity_order[min_severity]

        async with AsyncSessionLocal() as db:
            stmt = select(Anomaly).where(
                and_(
                    Anomaly.entity_id == entity_id,
                    Anomaly.is_acknowledged == False,
                )
            ).order_by(desc(Anomaly.detected_at)).limit(20)
            result = await db.execute(stmt)
            anomalies = result.scalars().all()

        return [
            {
                "id": a.id,
                "kpi_name": a.kpi_name,
                "severity": a.severity,
                "headline": a.headline,
                "sigma_score": round(a.sigma_score, 2),
                "urgency": a.urgency,
                "recommended_action": a.recommended_action,
                "detected_at": a.detected_at.isoformat(),
            }
            for a in anomalies
            if severity_order.get(a.severity, 0) >= min_level
        ]


# ── Singleton ─────────────────────────────────────────────────────────────────
anomaly_engine = AnomalyEngine()
