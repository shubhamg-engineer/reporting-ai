"""
Redis Client + 7-Day Rolling Memory Service
============================================
Two responsibilities:
  1. redis_client     — raw async Redis connection (cache, pub/sub)
  2. MemoryService    — 7-day rolling session context per user

LLM CONTEXT:
- Session key format: compliance:session:{user_id}
- Each session stores a list of {role, content, timestamp} dicts
- TTL resets on every write (sliding window)
- memory_service is injected as a FastAPI dependency
"""

import json
from datetime import datetime, timezone
from typing import Any

import redis.asyncio as aioredis

from app.core.config import settings

# ── Raw Redis client ──────────────────────────────────────────────────────────
redis_client = aioredis.from_url(
    settings.REDIS_URL,
    encoding="utf-8",
    decode_responses=True,
)

SESSION_KEY = "compliance:session:{user_id}"
TTL_SECONDS = settings.MEMORY_TTL_DAYS * 86_400


class MemoryService:
    """
    7-day rolling memory for Compliance AI sessions.

    Each user has a Redis list storing their last N interactions.
    The TTL slides on every write so active users never expire mid-session.
    """

    def __init__(self, client: aioredis.Redis):
        self.client = client
        self.max_entries = 200   # Cap list length to avoid unbounded growth

    def _key(self, user_id: str) -> str:
        return SESSION_KEY.format(user_id=user_id)

    async def append(self, user_id: str, role: str, content: str, metadata: dict | None = None) -> None:
        """Append a message to the user's session memory."""
        key = self._key(user_id)
        entry = json.dumps({
            "role": role,        # "user" | "assistant" | "system"
            "content": content,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "metadata": metadata or {},
        })
        pipe = self.client.pipeline()
        pipe.rpush(key, entry)
        pipe.ltrim(key, -self.max_entries, -1)   # Keep last N entries only
        pipe.expire(key, TTL_SECONDS)             # Slide TTL on every write
        await pipe.execute()

    async def get_context(self, user_id: str, last_n: int = 20) -> list[dict]:
        """Retrieve the last N messages for a user's session."""
        key = self._key(user_id)
        raw_entries = await self.client.lrange(key, -last_n, -1)
        return [json.loads(e) for e in raw_entries]

    async def get_full_session(self, user_id: str) -> list[dict]:
        """Retrieve the complete 7-day session history."""
        key = self._key(user_id)
        raw_entries = await self.client.lrange(key, 0, -1)
        return [json.loads(e) for e in raw_entries]

    async def clear_session(self, user_id: str) -> None:
        """Clear a user's session (used for testing or explicit reset)."""
        await self.client.delete(self._key(user_id))

    async def has_recent_alert(self, user_id: str, alert_key: str, hours: int = 24) -> bool:
        """
        Check if a specific alert has already been sent to this user
        within the last N hours. Prevents duplicate alert spam.

        alert_key format: "deadline:{deadline_id}" | "regulation:{reg_id}"
        """
        dedup_key = f"compliance:alert_dedup:{user_id}:{alert_key}"
        exists = await self.client.exists(dedup_key)
        return bool(exists)

    async def mark_alert_sent(self, user_id: str, alert_key: str, hours: int = 24) -> None:
        """Record that an alert was sent. Expires after N hours."""
        dedup_key = f"compliance:alert_dedup:{user_id}:{alert_key}"
        await self.client.setex(dedup_key, hours * 3600, "1")

    async def cache_set(self, key: str, value: Any, ttl: int = settings.CACHE_TTL_SECONDS) -> None:
        """Generic cache write."""
        await self.client.setex(f"compliance:cache:{key}", ttl, json.dumps(value))

    async def cache_get(self, key: str) -> Any | None:
        """Generic cache read. Returns None if expired or missing."""
        raw = await self.client.get(f"compliance:cache:{key}")
        return json.loads(raw) if raw else None


# ── Singleton instance ────────────────────────────────────────────────────────
memory_service = MemoryService(redis_client)


async def get_memory_service() -> MemoryService:
    """FastAPI dependency."""
    return memory_service
