from sqlalchemy import Column, Integer, String, Float, DateTime, JSON
from datetime import datetime, timezone
from app.core.database import Base

class KPISnapshot(Base):
    __tablename__ = "kpi_snapshots"
    
    id = Column(Integer, primary_key=True, index=True)
    metric_name = Column(String, index=True, nullable=False)
    value = Column(Float, nullable=False)
    unit = Column(String, nullable=True) # e.g., 'USD', '%', 'Count'
    period = Column(String, nullable=True)
    delta_mom = Column(Float, nullable=True)
    delta_yoy = Column(Float, nullable=True)
    vs_budget = Column(Float, nullable=True)
    entity_id = Column(String, nullable=True)
    department = Column(String, nullable=True)
    confidence = Column(Float, default=1.0)
    timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    source = Column(String, nullable=True) # e.g., 'Salesforce', 'Stripe'
    metadata_json = Column(JSON, nullable=True) # additional context
