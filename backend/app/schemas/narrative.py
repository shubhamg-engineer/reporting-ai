from pydantic import BaseModel
from typing import List, Optional, Dict, Any

class NarrativeRequest(BaseModel):
    kpis: List[Dict[str, Any]]
    persona: str = "CEO"
    context: Optional[str] = None

class KPINarrative(BaseModel):
    metric: str
    value: str
    direction: str # 'UP'|'DOWN'|'STABLE'
    why: str
    severity: str # 'CRITICAL'|'HIGH'|'MEDIUM'|'LOW'|'POSITIVE'

class Anomaly(BaseModel):
    metric: str
    description: str
    detected_at: str

class MemoryLink(BaseModel):
    reference: str
    date: str
    resolution: Optional[str] = None

class NarrativeResponse(BaseModel):
    headline: str
    summary: str
    kpi_narratives: List[KPINarrative]
    anomalies: List[Anomaly]
    memory_links: List[MemoryLink]
    confidence: float
