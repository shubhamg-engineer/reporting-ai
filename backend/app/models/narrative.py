from sqlalchemy import Column, Integer, String, Float, DateTime, JSON
from datetime import datetime, timezone
from app.core.database import Base

class NarrativeReport(Base):
    __tablename__ = "narrative_reports"

    id = Column(Integer, primary_key=True, index=True)
    headline = Column(String, nullable=False)
    summary = Column(String, nullable=False)
    kpi_narratives = Column(JSON, nullable=True)   # List of {metric, value, direction, why, severity}
    anomalies = Column(JSON, nullable=True)         # List of {metric, description, detected_at}
    memory_links = Column(JSON, nullable=True)      # List of {reference, date, resolution}
    confidence = Column(Float, default=1.0)
    persona = Column(String, default="CEO")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
