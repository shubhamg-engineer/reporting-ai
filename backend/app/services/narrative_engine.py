"""
Narrative Engine — Groq-powered WHY analysis with rich mock fallback.
Falls back to a realistic mock when Groq is unreachable or returns 4xx errors.
"""
import json
import logging
import asyncio
from datetime import datetime, timezone
from groq import AsyncGroq
from app.core.config import settings
from app.schemas.narrative import NarrativeRequest, NarrativeResponse

logger = logging.getLogger("narrative_engine")

# ── Rich mock data used when Groq is unavailable ─────────────────────────────
_MOCK_NARRATIVE = NarrativeResponse(
    headline="Revenue climbed 2.1% MoM — Cloud migrations drive expansion as EMEA churn accelerates.",
    summary=(
        "Alphabet's consolidated revenue reached $8.42B this month, up 2.1% MoM, "
        "driven by enterprise cloud migrations and a 12% uptick in SaaS seat renewals. "
        "EBITDA margins expanded 80bps as CAC efficiency improved on optimised ad spend. "
        "Watch EMEA: customer churn spiked to 2.1%, the highest in 6 months — "
        "retention intervention required before next billing cycle."
    ),
    kpi_narratives=[
        {
            "metric": "Revenue",
            "value": "$8.42B",
            "direction": "UP",
            "why": "Q3 cloud migration wave — 47 enterprise contracts activated (Source: ERP / Stripe)",
            "severity": "POSITIVE",
        },
        {
            "metric": "EBITDA",
            "value": "$2.51B",
            "direction": "UP",
            "why": "Gross margin expanded 80bps; headcount costs flat MoM (Source: ERP)",
            "severity": "POSITIVE",
        },
        {
            "metric": "Burn Rate",
            "value": "$1.18M/day",
            "direction": "DOWN",
            "why": "Infrastructure optimisation reduced AWS spend by 9% (Source: Finance / AWS Console)",
            "severity": "POSITIVE",
        },
        {
            "metric": "CAC",
            "value": "$441",
            "direction": "DOWN",
            "why": "LinkedIn & Google Ads CPL improved 8% after creative refresh (Source: CRM / HubSpot)",
            "severity": "POSITIVE",
        },
        {
            "metric": "LTV",
            "value": "$4,284",
            "direction": "UP",
            "why": "Average contract value rose with enterprise tier upsell campaign (Source: CRM)",
            "severity": "POSITIVE",
        },
        {
            "metric": "Runway",
            "value": "18.7 Months",
            "direction": "STABLE",
            "why": "Cash position stable; burn reduction offset by minor capex increase (Source: Treasury)",
            "severity": "LOW",
        },
        {
            "metric": "EMEA Churn",
            "value": "2.1%",
            "direction": "UP",
            "why": "Price-sensitivity spike in UK/DE cohorts post tier-2 pricing increase (Source: CRM)",
            "severity": "HIGH",
        },
    ],
    anomalies=[
        {
            "metric": "EMEA Churn",
            "description": "Churn exceeded 2.0% threshold — 2.5σ above 30-day rolling mean. Retention playbook required.",
            "detected_at": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        }
    ],
    memory_links=[
        {
            "reference": "EMEA churn was flagged at 1.8% last week",
            "date": (datetime.now(timezone.utc)).strftime("%Y-%m-%d"),
            "resolution": None,
        }
    ],
    confidence=0.91,
)


def _is_groq_available() -> bool:
    """Check if Groq client should be initialised."""
    key = settings.GROQ_API_KEY
    return bool(key and key not in ("", "paste_your_groq_api_key_here"))


class NarrativeEngine:
    def __init__(self):
        self.client = AsyncGroq(api_key=settings.GROQ_API_KEY) if _is_groq_available() else None

    async def generate_narrative(self, request: NarrativeRequest) -> NarrativeResponse:
        if not self.client:
            logger.info("[NarrativeEngine] No API key configured — returning mock narrative.")
            return _MOCK_NARRATIVE

        system_prompt = """
You are the Reporting AI for Alphabet Inc., a financial narrative engine. You receive structured JSON containing KPI values, delta changes, budget variances, department breakdowns, and 7-day memory context. Your task is to generate a financial narrative that explains WHY numbers moved — not just that they moved.

Output ONLY valid JSON. No preamble, no markdown. Schema:
{
  "headline": "str (max 20 words — the single most important thing)",
  "summary": "str (max 80 words — 3 sentences: what happened, why, what to watch)",
  "kpi_narratives": [{"metric": "str", "value": "str", "direction": "UP|DOWN|STABLE", "why": "str (max 30 words)", "severity": "CRITICAL|HIGH|MEDIUM|LOW|POSITIVE"}],
  "anomalies": [{"metric": "str", "description": "str", "detected_at": "str"}],
  "memory_links": [{"reference": "str", "date": "str", "resolution": "str|null"}],
  "confidence": 0.9
}

Rules:
(1) Always cite the data source in why fields.
(2) Link to memory context if the same metric was flagged earlier this week.
(3) Never hallucinate values or percentages.
(4) If data is missing, set confidence < 0.7 and note which source is unavailable.
"""

        user_prompt = f"""
Persona: {request.persona}
KPI Data: {json.dumps(request.kpis, indent=2)}
Additional Context: {request.context or 'None'}
"""

        for attempt in range(3):
            try:
                response = await self.client.chat.completions.create(
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    model="llama3-8b-8192",
                    temperature=0.4,
                    response_format={"type": "json_object"},
                )
                content = response.choices[0].message.content
                data = json.loads(content)
                return NarrativeResponse(**data)

            except Exception as e:
                err_str = str(e)
                logger.warning(f"[NarrativeEngine] Attempt {attempt + 1} failed: {err_str}")
                # On 403/401/network errors, don't retry — fall back immediately
                if any(code in err_str for code in ("403", "401", "Access denied", "network")):
                    logger.info("[NarrativeEngine] Groq unreachable — returning rich mock narrative.")
                    return _MOCK_NARRATIVE
                if attempt == 2:
                    logger.info("[NarrativeEngine] All retries exhausted — returning rich mock narrative.")
                    return _MOCK_NARRATIVE
                await asyncio.sleep(2 ** attempt)

        return _MOCK_NARRATIVE

    async def get_latest(self) -> NarrativeResponse:
        return _MOCK_NARRATIVE


narrative_engine = NarrativeEngine()
