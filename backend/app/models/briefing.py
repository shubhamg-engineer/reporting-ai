from sqlalchemy import Column, Integer, String, DateTime, JSON
from datetime import datetime, timezone
from app.core.database import Base

class BriefingLog(Base):
    __tablename__ = "briefing_logs"

    id = Column(Integer, primary_key=True, index=True)
    trigger_type = Column(String, nullable=False)   # 'SCHEDULED_MORNING', 'SCHEDULED_NIGHT', 'ANOMALY', 'MANUAL'
    persona = Column(String, nullable=False)
    delivered_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    status = Column(String, default="DELIVERED")    # 'DELIVERED', 'FAILED', 'PENDING'
    report_json = Column(JSON, nullable=True)
