"""
Groq LLM Client
===============
Wraps the Groq API with:
  - Automatic retries with exponential backoff
  - Model routing (fast vs quality)
  - Structured JSON response parsing
  - Prompt token estimation
  - Async streaming support

LLM CONTEXT:
- Use groq_client.complete() for standard completions
- Use groq_client.complete_json() when you need parsed JSON output
- Model selection: FAST for Q&A / summaries, QUALITY for doc validation
"""

import asyncio
import json
import re
from enum import Enum
from typing import Any

import httpx
import structlog

from app.core.config import settings

logger = structlog.get_logger(__name__)


class GroqModel(str, Enum):
    FAST = "fast"       # Mixtral 8x7B — low latency
    QUALITY = "quality" # LLaMA 3 70B — higher accuracy


GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"


class GroqClient:
    """Async Groq API client with retry and JSON parsing."""

    def __init__(self):
        self._client = httpx.AsyncClient(
            headers={
                "Authorization": f"Bearer {settings.GROQ_API_KEY}",
                "Content-Type": "application/json",
            },
            timeout=30.0,
        )

    def _resolve_model(self, model: GroqModel) -> str:
        return {
            GroqModel.FAST: settings.GROQ_MODEL_FAST,
            GroqModel.QUALITY: settings.GROQ_MODEL_QUALITY,
        }[model]

    async def complete(
        self,
        system_prompt: str,
        user_message: str,
        model: GroqModel = GroqModel.FAST,
        max_tokens: int | None = None,
        temperature: float | None = None,
    ) -> str:
        """
        Send a completion request. Returns raw text response.
        Retries up to GROQ_MAX_RETRIES times on failure.
        """
        payload = {
            "model": self._resolve_model(model),
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user",   "content": user_message},
            ],
            "max_tokens": max_tokens or settings.GROQ_MAX_TOKENS,
            "temperature": temperature or settings.GROQ_TEMPERATURE,
        }

        for attempt in range(settings.GROQ_MAX_RETRIES):
            try:
                response = await self._client.post(GROQ_API_URL, json=payload)
                response.raise_for_status()
                data = response.json()
                content = data["choices"][0]["message"]["content"]
                logger.debug("groq.complete.success", model=model, attempt=attempt)
                return content

            except httpx.HTTPStatusError as e:
                logger.warning("groq.complete.http_error", status=e.response.status_code, attempt=attempt)
                if e.response.status_code in (429, 503) and attempt < settings.GROQ_MAX_RETRIES - 1:
                    await asyncio.sleep(settings.GROQ_RETRY_DELAY_SECONDS * (2 ** attempt))
                    continue
                raise

            except Exception as e:
                logger.error("groq.complete.error", error=str(e), attempt=attempt)
                if attempt < settings.GROQ_MAX_RETRIES - 1:
                    await asyncio.sleep(settings.GROQ_RETRY_DELAY_SECONDS * (2 ** attempt))
                    continue
                raise

        raise RuntimeError("Groq API failed after max retries")

    async def complete_json(
        self,
        system_prompt: str,
        user_message: str,
        model: GroqModel = GroqModel.FAST,
    ) -> dict[str, Any]:
        """
        Request a JSON response from Groq.
        Strips markdown fences if present and parses the result.
        Raises ValueError if response is not valid JSON.
        """
        json_system = system_prompt + "\n\nCRITICAL: Respond ONLY with valid JSON. No preamble. No markdown backticks."
        raw = await self.complete(json_system, user_message, model=model)

        # Strip markdown code fences if the model added them
        cleaned = re.sub(r"^```(?:json)?\n?", "", raw.strip())
        cleaned = re.sub(r"\n?```$", "", cleaned)

        try:
            return json.loads(cleaned)
        except json.JSONDecodeError as e:
            logger.error("groq.json_parse_failed", raw=raw[:200], error=str(e))
            raise ValueError(f"Groq returned invalid JSON: {e}") from e

    async def close(self):
        await self._client.aclose()


# ── Singleton ─────────────────────────────────────────────────────────────────
groq_client = GroqClient()


async def get_groq_client() -> GroqClient:
    """FastAPI dependency."""
    return groq_client
