from pydantic import BaseModel, Field
from typing import Optional, Dict, Any
from datetime import datetime

class KPISnapshotBase(BaseModel):
    metric_name: str
    value: float
    unit: Optional[str] = None
    period: Optional[str] = None
    delta_mom: Optional[float] = None
    delta_yoy: Optional[float] = None
    vs_budget: Optional[float] = None
    entity_id: Optional[str] = None
    department: Optional[str] = None
    confidence: float = 1.0
    source: Optional[str] = None
    metadata_json: Optional[Dict[str, Any]] = None

class KPISnapshotCreate(KPISnapshotBase):
    pass

class KPISnapshotResponse(KPISnapshotBase):
    id: int
    timestamp: datetime

    class Config:
        from_attributes = True
