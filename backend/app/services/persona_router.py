import json
from groq import AsyncGroq
from app.core.config import settings
from pydantic import BaseModel
from typing import List, Dict, Any, Optional

PERSONA_SYSTEM_PROMPTS = {
    "FOUNDER": "You are briefing the founder. Be direct, high-energy, metric-dense. Focus on growth, burn, and market position. No jargon. Max 150 words per section.",
    "CFO": "You are briefing the CFO. Be precise, cite line items, highlight variance vs budget. Use technical financial language. Include risk factors and cash flow implications.",
    "FINANCE_TEAM": "You are briefing the Finance Team. Provide full transaction-level context. Include formulas, data sources, reconciliation notes. Technical and comprehensive.",
    "BOARD": "You are briefing the Board of Directors. Executive summary style. Focus on strategic implications, governance risks, and 90-day outlook. One page maximum per topic.",
    "OPS_LEAD": "You are briefing the Operations Lead. Focus on operational metrics: headcount efficiency, CAC, LTV, dept spend. Actionable, tied to OKRs.",
}

class PersonaSection(BaseModel):
    title: str
    content: str

class PersonaReport(BaseModel):
    persona: str
    report_title: str
    sections: List[PersonaSection]
    word_count: int
    delivery_format: str

class PersonaRouter:
    def __init__(self):
        self.client = AsyncGroq(api_key=settings.GROQ_API_KEY) if settings.GROQ_API_KEY and settings.GROQ_API_KEY not in ("", "paste_your_groq_api_key_here") else None

    async def format_for_persona(self, persona: str, narrative_data: Dict[str, Any]) -> PersonaReport:
        persona_key = persona.upper().replace(" ", "_")
        system_instruction = PERSONA_SYSTEM_PROMPTS.get(persona_key, PERSONA_SYSTEM_PROMPTS["FOUNDER"])

        if not self.client:
            return PersonaReport(
                persona=persona,
                report_title=f"Financial Briefing — {persona}",
                sections=[
                    PersonaSection(title="Executive Summary", content=narrative_data.get("summary", "No narrative available.")),
                    PersonaSection(title="Key Movements", content="\n".join(
                        [f"• {k['metric']} ({k['value']}): {k['why']}" for k in narrative_data.get("kpi_narratives", [])]
                    )),
                ],
                word_count=150,
                delivery_format="IN_APP",
            )

        system_prompt = f"""{system_instruction}

You receive a structured financial report JSON. Re-format it into sections appropriate for your audience.
Output ONLY valid JSON matching this schema exactly:
{{
  "persona": "{persona}",
  "report_title": "string",
  "sections": [{{"title": "string", "content": "string"}}],
  "word_count": 0,
  "delivery_format": "IN_APP"
}}"""

        try:
            resp = await self.client.chat.completions.create(
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": json.dumps(narrative_data)},
                ],
                model="llama3-8b-8192",
                temperature=0.3,
                response_format={"type": "json_object"},
            )
            data = json.loads(resp.choices[0].message.content)
            return PersonaReport(**data)
        except Exception as e:
            return PersonaReport(
                persona=persona,
                report_title=f"Financial Briefing — {persona}",
                sections=[PersonaSection(title="Error", content=str(e))],
                word_count=0,
                delivery_format="IN_APP",
            )

persona_router = PersonaRouter()
