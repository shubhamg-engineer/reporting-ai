import json
import random
from groq import AsyncGroq
from app.core.config import settings
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime, timezone

class MarketSignal(BaseModel):
    id: int
    title: str
    source: str
    relevance_score: float      # 0.0 to 1.0
    impact_areas: List[str]
    flash_summary: str          # Founder-style (< 30 words)
    full_analysis: Optional[str] = None   # CFO-style
    detected_at: str

# In-memory store for signals (Redis-ready interface)
_signal_store: List[dict] = []
_signal_counter = 0

MOCK_SIGNALS = [
    {"title": "Microsoft Azure Expands India Region", "source": "TechCrunch", "impact_areas": ["Cloud Revenue", "Enterprise Sales"]},
    {"title": "RBI Raises Repo Rate by 25bps", "source": "Economic Times", "impact_areas": ["Working Capital Cost", "Runway"]},
    {"title": "AWS announces 15% price cuts on compute", "source": "AWS Blog", "impact_areas": ["CAC", "Competitor Pricing", "Gross Margin"]},
    {"title": "India SaaS market projected to reach $50B by 2030", "source": "Nasscom", "impact_areas": ["LTV", "Revenue", "TAM"]},
    {"title": "USD/INR exchange rate hits 85.5", "source": "Bloomberg", "impact_areas": ["EBITDA", "Burn Rate", "International Revenue"]},
]

class MarketWatchAgent:
    def __init__(self):
        self.client = AsyncGroq(api_key=settings.GROQ_API_KEY) if settings.GROQ_API_KEY and settings.GROQ_API_KEY not in ("", "paste_your_groq_api_key_here") else None

    async def get_signals(self) -> List[MarketSignal]:
        global _signal_store
        if not _signal_store:
            await self._seed_mock_signals()
        return [MarketSignal(**s) for s in _signal_store]

    async def add_signal(self, title: str, source: str, impact_areas: List[str]) -> MarketSignal:
        global _signal_counter, _signal_store
        _signal_counter += 1
        flash = await self._generate_flash(title, impact_areas)
        signal = {
            "id": _signal_counter,
            "title": title,
            "source": source,
            "relevance_score": round(random.uniform(0.5, 1.0), 2),
            "impact_areas": impact_areas,
            "flash_summary": flash,
            "full_analysis": None,
            "detected_at": datetime.now(timezone.utc).isoformat(),
        }
        _signal_store.insert(0, signal)
        return MarketSignal(**signal)

    async def _seed_mock_signals(self):
        global _signal_counter
        for raw in MOCK_SIGNALS:
            _signal_counter += 1
            _signal_store.append({
                "id": _signal_counter,
                "title": raw["title"],
                "source": raw["source"],
                "relevance_score": round(random.uniform(0.55, 0.98), 2),
                "impact_areas": raw["impact_areas"],
                "flash_summary": f"{raw['title']} may affect {', '.join(raw['impact_areas'][:2])}.",
                "full_analysis": None,
                "detected_at": datetime.now(timezone.utc).isoformat(),
            })

    async def _generate_flash(self, title: str, impact_areas: List[str]) -> str:
        if not self.client:
            return f"{title} may affect {', '.join(impact_areas[:2])}."
        try:
            resp = await self.client.chat.completions.create(
                messages=[{"role": "user", "content": f"In 20 words max, explain the financial impact of: '{title}'. Impact areas: {impact_areas}. Be direct."}],
                model="llama3-8b-8192",
                temperature=0.3,
                max_tokens=60,
            )
            return resp.choices[0].message.content.strip()
        except Exception:
            return f"{title} may affect {', '.join(impact_areas[:2])}."

market_watch_agent = MarketWatchAgent()
