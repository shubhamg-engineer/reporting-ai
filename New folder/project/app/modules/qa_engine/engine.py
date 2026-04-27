"""
Report Q&A Engine
==================
Module: qa_engine
Allows any stakeholder to ask natural language questions about any
generated report. Groq answers grounded in the exact report data.

LLM CONTEXT:
- Every GeneratedReport automatically gets a Q&A session
- First question: full report data snapshot injected as context
- Follow-up questions: only last 5 turns + new question (keeps tokens lean)
- Session stored in Redis (30-day TTL) AND ReportQASession table
- Every question logged for audit trail
"""

import json
from datetime import datetime, timezone
from typing import Optional

import structlog

from app.core.groq_client import groq_client, GroqModel
from app.core.redis_client import memory_service
from app.core.database import AsyncSessionLocal
from app.models.models import GeneratedReport, ReportQASession
from sqlalchemy import select

logger = structlog.get_logger(__name__)

QA_SYSTEM_PROMPT = """
You are Reporting AI, the financial intelligence assistant for Alphabet Inc.
You have been given the complete data for a specific financial report.

Answer the user's question using ONLY the data provided in this conversation.

Rules:
- Cite specific numbers from the report. Always include the period.
- If the question requires a calculation, show the formula and result clearly.
- If the data does not contain the answer, say exactly: "This report does not contain data on [topic]." Never guess.
- If the question is about a future period, say you can only speak to historical data in this report.
- Tone: adapt to the requester's role.
  - board / investor → formal, precise
  - founder → direct, plain English, use ₹
  - cfo / finance → analytical, include numbers
- Format: direct answer first (1-2 sentences), then supporting detail.
- Max 200 words per response.
""".strip()


class QAEngine:

    async def ask(
        self,
        report_id: str,
        question: str,
        user_id: str,
        user_role: str = "cfo",
        entity_id: str = "",
    ) -> dict:
        """
        Answer a question about a specific report.
        Returns structured response with answer + session metadata.
        """
        # 1. Fetch report data
        report_data = await self._get_report_data(report_id)
        if not report_data:
            return {"answer": "Report not found or data unavailable.", "session_id": None}

        # 2. Get or create Redis session
        session_key = f"reporting:qa:{report_id}:{user_id}"
        session_history = await memory_service.get_context(session_key, last_n=10)

        # 3. Build messages
        messages = self._build_messages(session_history, report_data, question, len(session_history) == 0)

        # 4. Call Groq
        response = await groq_client.complete(
            system_prompt=QA_SYSTEM_PROMPT,
            user_message=messages,
            model=GroqModel.FAST,
        )

        # 5. Store in Redis session
        await memory_service.append(session_key, "user", question, {"report_id": report_id})
        await memory_service.append(session_key, "assistant", response, {"report_id": report_id})

        # 6. Log to DB
        await self._log_qa(report_id, user_id, user_role, question, response, entity_id)

        logger.info("qa_engine.answered",
                    report_id=report_id, user_id=user_id,
                    question_len=len(question), answer_len=len(response))

        return {
            "question": question,
            "answer": response,
            "report_id": report_id,
            "user_role": user_role,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    async def _get_report_data(self, report_id: str) -> Optional[dict]:
        """Fetch report data snapshot from DB."""
        # Check Redis cache first
        cache_key = f"report_data:{report_id}"
        cached = await memory_service.cache_get(cache_key)
        if cached:
            return cached

        async with AsyncSessionLocal() as db:
            stmt = select(GeneratedReport).where(GeneratedReport.id == report_id)
            result = await db.execute(stmt)
            report = result.scalar_one_or_none()
            if not report or not report.data_snapshot:
                return None
            await memory_service.cache_set(cache_key, report.data_snapshot, ttl=86400)
            return report.data_snapshot

    def _build_messages(
        self,
        history: list[dict],
        report_data: dict,
        question: str,
        is_first_question: bool,
    ) -> str:
        """
        Build the user message. First question: inject full report data.
        Follow-up questions: only inject last 5 turns + new question.
        """
        parts = []

        if is_first_question:
            # Inject report data as context (truncated to 5k chars)
            data_str = json.dumps(report_data, indent=2, default=str)
            if len(data_str) > 5000:
                data_str = data_str[:5000] + "\n... [truncated for context window]"
            parts.append("=== REPORT DATA ===")
            parts.append(data_str)
            parts.append("=== END REPORT DATA ===")
            parts.append("")
        else:
            # Include last 5 Q&A turns for context
            recent = history[-10:]  # 5 turns = 10 messages
            if recent:
                parts.append("=== CONVERSATION HISTORY ===")
                for msg in recent:
                    role = msg.get("role", "user").upper()
                    parts.append(f"{role}: {msg.get('content', '')}")
                parts.append("=== END HISTORY ===")
                parts.append("")

        parts.append(f"QUESTION: {question}")
        return "\n".join(parts)

    async def _log_qa(
        self,
        report_id: str,
        user_id: str,
        user_role: str,
        question: str,
        answer: str,
        entity_id: str,
    ) -> None:
        async with AsyncSessionLocal() as db:
            # Find existing session or create new
            stmt = select(ReportQASession).where(
                ReportQASession.report_id == report_id,
                ReportQASession.user_id == user_id,
            )
            result = await db.execute(stmt)
            session = result.scalar_one_or_none()

            if session:
                session.messages.append({
                    "role": "user", "content": question,
                    "timestamp": datetime.now(timezone.utc).isoformat()
                })
                session.messages.append({
                    "role": "assistant", "content": answer,
                    "timestamp": datetime.now(timezone.utc).isoformat()
                })
                session.question_count += 1
                session.last_active = datetime.now(timezone.utc)
            else:
                session = ReportQASession(
                    report_id=report_id,
                    user_id=user_id,
                    user_role=user_role,
                    messages=[
                        {"role": "user", "content": question,
                         "timestamp": datetime.now(timezone.utc).isoformat()},
                        {"role": "assistant", "content": answer,
                         "timestamp": datetime.now(timezone.utc).isoformat()},
                    ],
                    question_count=1,
                    entity_id=entity_id,
                )
            db.add(session)
            await db.commit()


# ── Singleton ─────────────────────────────────────────────────────────────────
qa_engine = QAEngine()
