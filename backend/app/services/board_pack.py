"""
Board Pack Engine — generates an 8-section structured board pack report.
Sections per PRD:
 1. Executive Summary
 2. Revenue & Growth
 3. Profitability (EBITDA, Gross Margin)
 4. Cash & Runway
 5. Customer Metrics (CAC, LTV, Churn)
 6. Department Spend vs Budget
 7. Risk & Anomalies
 8. 90-Day Outlook
"""
import json
from groq import AsyncGroq
from app.core.config import settings
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
from datetime import datetime, timezone

class BoardSection(BaseModel):
    section_number: int
    title: str
    content: str
    data_tables: Optional[List[Dict[str, Any]]] = None

class BoardPack(BaseModel):
    generated_at: str
    period: str
    persona: str
    sections: List[BoardSection]
    executive_headline: str
    confidence: float

SECTION_TITLES = [
    "Executive Summary",
    "Revenue & Growth",
    "Profitability — EBITDA & Gross Margin",
    "Cash Position & Runway",
    "Customer Metrics — CAC, LTV & Churn",
    "Department Spend vs Budget",
    "Risk Register & Anomalies",
    "90-Day Outlook & Recommendations",
]

class BoardPackEngine:
    def __init__(self):
        self.client = AsyncGroq(api_key=settings.GROQ_API_KEY) if settings.GROQ_API_KEY and settings.GROQ_API_KEY not in ("", "paste_your_groq_api_key_here") else None

    async def generate(self, kpi_data: List[Dict], anomalies: List[Dict], persona: str = "BOARD") -> BoardPack:
        now = datetime.now(timezone.utc)
        period = now.strftime("%B %Y")

        if not self.client:
            return self._mock_pack(period, persona, kpi_data)

        system_prompt = f"""You are Alphabet Inc.'s Board Pack AI. Generate a structured 8-section board pack report.
Output ONLY valid JSON. No markdown. Schema:
{{
  "generated_at": "ISO datetime",
  "period": "{period}",
  "persona": "{persona}",
  "executive_headline": "string (max 20 words)",
  "confidence": 0.9,
  "sections": [
    {{
      "section_number": 1,
      "title": "string",
      "content": "string (max 200 words, professional board-level prose)",
      "data_tables": null
    }}
  ]
}}
Generate all 8 sections: {', '.join(SECTION_TITLES)}"""

        try:
            resp = await self.client.chat.completions.create(
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"KPI Data: {json.dumps(kpi_data)}\nAnomalies: {json.dumps(anomalies)}"},
                ],
                model="llama3-8b-8192",
                temperature=0.35,
                response_format={"type": "json_object"},
            )
            data = json.loads(resp.choices[0].message.content)
            return BoardPack(**data)
        except Exception as e:
            return self._mock_pack(period, persona, kpi_data, error=str(e))

    def _mock_pack(self, period: str, persona: str, kpi_data: List[Dict], error: str = None) -> BoardPack:
        sections = []
        for i, title in enumerate(SECTION_TITLES, 1):
            content = f"[Board pack section for '{title}'] — Configure GROQ_API_KEY to enable AI generation."
            if error:
                content = f"AI generation failed: {error}. Showing template."
            sections.append(BoardSection(section_number=i, title=title, content=content))
        return BoardPack(
            generated_at=datetime.now(timezone.utc).isoformat(),
            period=period,
            persona=persona,
            sections=sections,
            executive_headline="Board pack generated. Configure GROQ_API_KEY for AI-powered insights.",
            confidence=0.0,
        )

board_pack_engine = BoardPackEngine()
