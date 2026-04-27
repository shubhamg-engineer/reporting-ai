from pydantic import BaseModel
from typing import Optional
from datetime import datetime

class AnomalyBase(BaseModel):
    metric_name: str
    severity: str
    description: str

class AnomalyCreate(AnomalyBase):
    pass

class AnomalyResponse(AnomalyBase):
    id: int
    detected_at: datetime
    resolved: bool
    resolved_at: Optional[datetime] = None

    class Config:
        from_attributes = True
