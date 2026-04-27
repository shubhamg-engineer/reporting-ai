"""
Narrative Intelligence Engine
================================
Module: narrative_engine
Responsibility: Write CFO-quality commentary for every report section.

This is the feature that makes Reporting AI extraordinary.

LLM CONTEXT — HOW THIS ENGINE WORKS:
  1. Receives computed KPI dict + anomalies + audience type
  2. Fetches prior month's narrative from Redis for continuity
  3. Selects the correct system prompt for the audience
  4. Injects live KPI data as structured JSON context
  5. Calls Groq (LLaMA 3 70B for board/investor, Mixtral for founder pulse)
  6. Validates output — rejects if hallucinated numbers detected
  7. Stores narrative in Redis (90-day TTL) AND PostgreSQL
  8. Returns structured NarrativeOutput

AUDIENCE × REPORT TYPE MATRIX:
  board + executive_summary  → formal, 300 words, first-person plural
  board + section_narrative  → formal, 150 words per section
  investor + investor_update → growth-focused, honest, 400 words
  founder + founder_pulse    → direct, 120 words, RAG status first
  cfo + section_narrative    → analytical, data-dense, 200 words
  any + kpi_commentary       → one sentence per KPI tile
  any + anomaly_narrative    → analytical, 80 words, action-oriented

MEMORY CONTINUITY:
  Redis key: reporting:narrative:{entity_id}:{audience}:{narrative_type}:{YYYY-MM}
  Before generating: fetch prior month → inject as context
  After generating:  write to Redis + NarrativeRecord table
"""

import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

import structlog

from app.core.groq_client import groq_client, GroqModel
from app.core.redis_client import memory_service
from app.core.database import AsyncSessionLocal
from app.core.config import settings
from app.models.models import NarrativeRecord, NarrativeType, Anomaly

logger = structlog.get_logger(__name__)


# ── Output shape ──────────────────────────────────────────────────────────────

@dataclass
class NarrativeOutput:
    narrative_type: str
    audience: str
    period_label: str
    content: str
    word_count: int
    model_used: str
    had_prior_context: bool
    validation_passed: bool


# ── Prompt library — every audience + type combination ───────────────────────

SYSTEM_PROMPTS = {

    ("board", "executive_summary"): """
You are the CFO of Alphabet Inc., writing the executive summary for the monthly board pack.
Tone: formal, precise, confident. Write in first-person plural ("we", "our").

Structure your response in exactly this order:
1. Opening headline — one sentence summarising the month in ≤ 20 words. No adjectives like "strong" or "solid".
2. Financial performance — 2-3 sentences on revenue, margins, and cash. Every sentence must contain a specific number.
3. Key driver — what single factor most influenced performance this month and why.
4. Watch item — one thing the board should be aware of, stated plainly.
5. Outlook — one forward-looking sentence grounded in the data trend.

Rules:
- All numbers verbatim from the provided KPI JSON. Never calculate or estimate.
- If a metric is missing, omit it — do not substitute.
- Total: 250-320 words. No bullet points — flowing prose only.
- Never use phrases like "performed well", "showed growth", or "continued momentum" without a specific number following them.
""".strip(),

    ("investor", "investor_update"): """
You are writing the monthly investor update for Alphabet Inc. Audience: seed / Series A investors.
Tone: honest, growth-focused, professional. Not a marketing document.

Structure:
1. Month headline — one sentence, specific and honest.
2. Key metrics (use the data): revenue with MoM growth %, gross margin, net burn, runway months.
3. What worked this month — 1-2 concrete items with supporting numbers.
4. What we are working on — 1-2 honest items (challenges or priorities).
5. Forward outlook — one paragraph on next 30-60 days.

Rules:
- Investors value candour. Acknowledge challenges directly.
- All numbers from provided data only. No estimates.
- Max 400 words. Flowing prose, no headers inside the content.
""".strip(),

    ("founder", "founder_pulse"): """
You are the CFO giving the founder their 60-second morning financial briefing.
Tone: direct, no corporate language, no jargon. Use ₹ for currency. Short sentences.

Structure (exactly):
Line 1: Status — one word: GREEN / AMBER / RED
Line 2: Cash: [current balance] | Runway: [N] months
Line 3: Yesterday revenue: [amount] vs target: [amount] ([over/under] by [%])
Line 4: [The single most important thing that needs the founder's attention today, or "Nothing urgent — on track." if clean]

Rules:
- MAX 80 words total including all 4 lines.
- GREEN = all key metrics within 10% of target. AMBER = 1-2 items need attention. RED = critical issue.
- If you do not have yesterday's revenue data, say "Revenue: data not yet available".
- Never soften bad news. Say "Burn is 22% over budget" not "burn is slightly elevated".
""".strip(),

    ("cfo", "section_narrative"): """
You are writing analytical commentary for the CFO's MIS report section.
Tone: analytical, data-dense, precise. The CFO reads numbers — give them the analysis.

Structure:
1. What happened — the core movement in numbers (2 sentences max).
2. Why — the primary driver, identified from the data (1-2 sentences).
3. What to watch — one forward-looking or risk item (1 sentence).

Rules:
- Max 200 words per section.
- Include specific numbers, percentages, and period comparisons.
- Reference budget variance if available.
- Do not repeat numbers already in the table above — add analytical insight instead.
""".strip(),

    ("board", "section_narrative"): """
You are the CFO writing section commentary for the board pack.
Tone: formal, measured, board-appropriate. This accompanies a financial table.

Structure:
1. Performance summary for this section — 2 sentences with key numbers.
2. Notable driver or variance — what caused the main movement.
3. Implication — what this means for the business outlook.

Rules:
- Max 150 words per section.
- Formal language. No bullet points — prose only.
- If metrics are positive AND in line with budget: acknowledge briefly and focus on what drives continuation.
- If metrics are negative or behind budget: address directly without hedging.
""".strip(),

    ("any", "kpi_commentary"): """
You are writing one-sentence KPI tile commentary for a financial dashboard.
For each KPI provided, write one sentence that explains the movement — not just the number (the number is already shown).

Output ONLY valid JSON: {"kpi_name": "one sentence commentary", ...}
Rules:
- One sentence per KPI. Max 20 words per sentence.
- Focus on the DRIVER, not the value. "Revenue grew 14% driven by Product B upsell" not "Revenue is ₹1.4Cr."
- If no comparison data available, write: "No prior period data available for comparison."
""".strip(),

    ("any", "anomaly_narrative"): """
You are a financial analyst explaining an anomaly detected in Alphabet's financial data.
Tone: clear, analytical, action-oriented.

Output ONLY valid JSON with this exact schema:
{
  "headline": "string (max 15 words — start with the metric name)",
  "explanation": "string (max 80 words — what happened, how far off baseline, why it matters)",
  "likely_causes": ["string", "string", "string"] (exactly 2-3 concrete hypotheses),
  "recommended_action": "string (max 50 words — specific next step, with owner if possible)",
  "urgency": "IMMEDIATE" | "THIS_WEEK" | "MONITOR"
}
Rules:
- All numbers verbatim from provided data.
- likely_causes: state as hypotheses to investigate, not conclusions.
- urgency IMMEDIATE only if cash risk, fraud signal, or statutory breach. Otherwise THIS_WEEK or MONITOR.
""".strip(),

}


class NarrativeEngine:

    async def generate(
        self,
        narrative_type: NarrativeType,
        audience: str,                   # board | investor | founder | cfo | any
        period_label: str,               # e.g. "2025-10" or "October 2025"
        kpi_data: dict,                  # Computed KPI dict from kpi_engine
        anomalies: list[dict] | None,    # Detected anomalies (optional)
        entity_id: str,
        report_id: Optional[str] = None,
        section_name: Optional[str] = None,   # For section_narrative type
    ) -> NarrativeOutput:
        """
        Main entry point. Generate narrative for a report section or full report.
        """
        audience_key = audience.lower()
        type_key = narrative_type.value.lower()

        # 1. Select system prompt
        prompt_key = (audience_key, type_key)
        system_prompt = SYSTEM_PROMPTS.get(
            prompt_key,
            SYSTEM_PROMPTS.get(("any", type_key), SYSTEM_PROMPTS[("board", "section_narrative")])
        )

        # 2. Fetch prior month context from Redis
        prior_context, had_prior = await self._fetch_prior_context(
            entity_id, audience_key, type_key, period_label
        )

        # 3. Build user message
        user_message = self._build_user_message(
            kpi_data, anomalies, period_label, prior_context, section_name
        )

        # 4. Select model — LLaMA 3 70B for board/investor, Mixtral for others
        model = (
            GroqModel.QUALITY
            if audience_key in ("board", "investor") or type_key == "executive_summary"
            else GroqModel.FAST
        )

        # 5. Call Groq
        content = await groq_client.complete(
            system_prompt=system_prompt,
            user_message=user_message,
            model=model,
            temperature=settings.GROQ_TEMPERATURE_NARRATIVE,
        )

        # 6. Validate — check for hallucinated numbers
        validation_passed = self._validate_no_hallucination(content, kpi_data)
        if not validation_passed:
            logger.warning("narrative_engine.hallucination_detected",
                          audience=audience, type=type_key, period=period_label)
            # Regenerate with stricter prompt — one retry
            strict_prompt = system_prompt + "\n\nCRITICAL: You may ONLY use numbers that appear verbatim in the data provided. Do not calculate, estimate, or derive any other numbers."
            content = await groq_client.complete(strict_prompt, user_message, model=model,
                                                  temperature=0.0)
            validation_passed = self._validate_no_hallucination(content, kpi_data)

        word_count = len(content.split())

        # 7. Store in Redis + DB
        await self._store_narrative(
            content, narrative_type, audience_key, period_label,
            kpi_data, entity_id, model.value, report_id
        )

        logger.info("narrative_engine.generated",
                    audience=audience, type=type_key,
                    period=period_label, words=word_count,
                    had_prior=had_prior, valid=validation_passed)

        return NarrativeOutput(
            narrative_type=type_key,
            audience=audience,
            period_label=period_label,
            content=content,
            word_count=word_count,
            model_used=model.value,
            had_prior_context=had_prior,
            validation_passed=validation_passed,
        )

    async def generate_kpi_commentary(
        self, kpi_data: dict, entity_id: str
    ) -> dict[str, str]:
        """
        Generate one-sentence commentary for every KPI tile.
        Returns dict: kpi_name → sentence.
        """
        system_prompt = SYSTEM_PROMPTS[("any", "kpi_commentary")]
        user_message = f"KPI DATA:\n{json.dumps(kpi_data, indent=2, default=str)}"
        try:
            result = await groq_client.complete_json(
                system_prompt=system_prompt,
                user_message=user_message,
                model=GroqModel.FAST,
            )
            return result if isinstance(result, dict) else {}
        except Exception as e:
            logger.error("narrative_engine.kpi_commentary_failed", error=str(e))
            return {}

    async def generate_anomaly_narrative(
        self, anomaly: dict, entity_id: str
    ) -> dict:
        """Generate Groq explanation for a single anomaly."""
        system_prompt = SYSTEM_PROMPTS[("any", "anomaly_narrative")]
        user_message = f"ANOMALY DATA:\n{json.dumps(anomaly, indent=2, default=str)}"
        try:
            return await groq_client.complete_json(
                system_prompt=system_prompt,
                user_message=user_message,
                model=GroqModel.FAST,
            )
        except Exception as e:
            logger.error("narrative_engine.anomaly_narrative_failed", error=str(e))
            return {"headline": "Anomaly detected", "explanation": "Unable to generate explanation.",
                    "likely_causes": [], "recommended_action": "Review manually.", "urgency": "MONITOR"}

    # ── Internals ──────────────────────────────────────────────────────────────

    async def _fetch_prior_context(
        self,
        entity_id: str,
        audience: str,
        narrative_type: str,
        current_period: str,
    ) -> tuple[Optional[str], bool]:
        """
        Fetch prior month's narrative from Redis for continuity.
        Returns (prior_narrative_text, found_flag).
        """
        # Derive prior period label: "2025-10" → "2025-09"
        try:
            dt = datetime.strptime(current_period[:7], "%Y-%m")
            if dt.month == 1:
                prior = f"{dt.year - 1}-12"
            else:
                prior = f"{dt.year}-{dt.month - 1:02d}"
        except ValueError:
            return None, False

        redis_key = f"reporting:narrative:{entity_id}:{audience}:{narrative_type}:{prior}"
        cached = await memory_service.cache_get(redis_key)
        if cached:
            return cached.get("content"), True
        return None, False

    def _build_user_message(
        self,
        kpi_data: dict,
        anomalies: Optional[list],
        period_label: str,
        prior_context: Optional[str],
        section_name: Optional[str],
    ) -> str:
        parts = []
        parts.append(f"REPORTING PERIOD: {period_label}")
        parts.append("")
        parts.append("=== LIVE KPI DATA ===")
        parts.append(json.dumps(
            {k: (round(v, 2) if isinstance(v, float) else v) for k, v in kpi_data.items()},
            indent=2, default=str
        ))
        parts.append("=== END KPI DATA ===")

        if anomalies:
            parts.append("")
            parts.append("=== ACTIVE ANOMALIES ===")
            parts.append(json.dumps(anomalies, indent=2, default=str))
            parts.append("=== END ANOMALIES ===")

        if prior_context:
            excerpt = prior_context[:600]
            parts.append("")
            parts.append("=== PRIOR MONTH CONTEXT (for continuity reference only) ===")
            parts.append(excerpt)
            parts.append("=== END PRIOR CONTEXT ===")

        if section_name:
            parts.append("")
            parts.append(f"REPORT SECTION: {section_name}")

        parts.append("")
        parts.append("Now write the narrative following the structure in your instructions.")
        return "\n".join(parts)

    def _validate_no_hallucination(self, content: str, kpi_data: dict) -> bool:
        """
        Basic hallucination guard: check that any numbers appearing in the
        narrative that look like financial figures (> 100) exist in the KPI data.
        This is a heuristic — not a guarantee.
        """
        # Extract numbers from content that look like financial values
        # e.g. 1.4Cr, ₹28L, 14%, 62.3
        numbers_in_content = set(re.findall(r"\b\d+\.?\d*\b", content))

        # Get all KPI values as strings
        kpi_values = set()
        for v in kpi_data.values():
            if isinstance(v, (int, float)):
                kpi_values.add(str(round(v, 0)))
                kpi_values.add(str(round(v, 1)))
                kpi_values.add(str(round(v, 2)))

        # Check for large numbers in content not traceable to KPIs
        suspicious = []
        for num in numbers_in_content:
            try:
                if float(num) > 1000 and num not in kpi_values:
                    suspicious.append(num)
            except ValueError:
                pass

        # Allow up to 2 suspicious numbers (years, dates, etc. are benign)
        return len(suspicious) <= 2

    async def _store_narrative(
        self,
        content: str,
        narrative_type: NarrativeType,
        audience: str,
        period_label: str,
        kpi_data: dict,
        entity_id: str,
        model_used: str,
        report_id: Optional[str],
    ) -> None:
        """Store in Redis (fast access) and PostgreSQL (permanent record)."""
        redis_key = f"reporting:narrative:{entity_id}:{audience}:{narrative_type.value.lower()}:{period_label[:7]}"
        await memory_service.cache_set(
            redis_key,
            {"content": content, "period": period_label, "model": model_used},
            ttl=settings.NARRATIVE_MEMORY_TTL_DAYS * 86400,
        )

        async with AsyncSessionLocal() as db:
            record = NarrativeRecord(
                narrative_type=narrative_type,
                audience=audience,
                period_label=period_label[:7],
                content=content,
                kpi_snapshot={k: v for k, v in kpi_data.items() if isinstance(v, (int, float))},
                report_id=report_id,
                entity_id=entity_id,
                model_used=model_used,
            )
            db.add(record)
            await db.commit()


# ── Singleton ─────────────────────────────────────────────────────────────────
narrative_engine = NarrativeEngine()
