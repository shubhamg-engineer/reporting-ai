import json
from groq import AsyncGroq
from app.core.config import settings
from pydantic import BaseModel
from typing import List, Optional

class QueryRequest(BaseModel):
    query: str
    persona: str = "CEO"

class QueryResponse(BaseModel):
    answer: str
    sources_cited: List[str]

class NLQueryEngine:
    def __init__(self):
        self.client = AsyncGroq(api_key=settings.GROQ_API_KEY) if settings.GROQ_API_KEY and settings.GROQ_API_KEY != "paste_your_groq_api_key_here" else None

    async def ask(self, request: QueryRequest, kpi_context: list) -> QueryResponse:
        if not self.client:
            return QueryResponse(
                answer="Natural Language Q&A is disabled because GROQ_API_KEY is not configured in .env.",
                sources_cited=[]
            )

        system_prompt = """
You are Reporting AI, the intelligent financial reporting assistant for Alphabet Inc. You have access to live financial data injected into this prompt as structured JSON. Answer the user’s question accurately, in plain English, always citing the data source and date. If the answer requires data you do not have, say so explicitly — never estimate.

Always: 
(1) Cite source and date: “As of [date], the KPI engine shows...” 
(2) State clearly WHO should do WHAT by WHEN if action is needed 
(3) Never hallucinate financial figures, percentages, or reference numbers.

Output as JSON:
{
  "answer": "string containing formatted response",
  "sources_cited": ["source 1", "source 2"]
}
"""

        user_prompt = f"""
Persona: {request.persona}
Current Data Context: {json.dumps([{
    'metric': k.metric_name, 
    'value': k.value, 
    'unit': k.unit, 
    'date': k.timestamp.isoformat()
} for k in kpi_context], default=str)}

User Question: {request.query}
"""

        try:
            response = await self.client.chat.completions.create(
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                model="llama3-8b-8192",
                temperature=0.3,
                response_format={"type": "json_object"}
            )
            
            content = response.choices[0].message.content
            data = json.loads(content)
            return QueryResponse(**data)
        except Exception as e:
            return QueryResponse(
                answer=f"Error generating answer: {str(e)}",
                sources_cited=[]
            )

nl_query_engine = NLQueryEngine()
