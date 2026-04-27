"""
Core Configuration
==================
All settings from environment variables. Never hardcode.

LLM CONTEXT: Add new config fields here. Access anywhere:
  from app.core.config import settings
"""

from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", case_sensitive=True)

    # ── App ────────────────────────────────────────────────────────────────────
    ENVIRONMENT: str = "development"
    DEBUG: bool = False
    SECRET_KEY: str = "change-me-in-production"
    CORS_ORIGINS: List[str] = ["http://localhost:3000"]

    # ── Database ───────────────────────────────────────────────────────────────
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/reporting_ai"

    # ── Redis ──────────────────────────────────────────────────────────────────
    REDIS_URL: str = "redis://localhost:6379/1"      # db=1 to separate from Compliance AI
    MEMORY_TTL_DAYS: int = 7
    NARRATIVE_MEMORY_TTL_DAYS: int = 90              # Keep narrative history longer
    CACHE_TTL_KPI_SECONDS: int = 3600                # 1 hour — KPI dashboard cache
    CACHE_TTL_REPORT_SECONDS: int = 86400            # 24 hours — generated report cache

    # ── Groq ───────────────────────────────────────────────────────────────────
    GROQ_API_KEY: str = ""
    GROQ_MODEL_NARRATIVE: str = "llama3-70b-8192"    # Quality — narratives, board pack
    GROQ_MODEL_FAST: str = "mixtral-8x7b-32768"      # Speed — Q&A, anomaly explain, KPI commentary
    GROQ_MAX_TOKENS: int = 2048
    GROQ_TEMPERATURE_NARRATIVE: float = 0.3          # Slightly creative for narrative
    GROQ_TEMPERATURE_FACTUAL: float = 0.05           # Near-zero for Q&A and anomaly explain
    GROQ_MAX_RETRIES: int = 3
    GROQ_RETRY_DELAY: float = 1.0

    # ── Anomaly detection ──────────────────────────────────────────────────────
    ANOMALY_SIGMA_WATCH: float = 1.5
    ANOMALY_SIGMA_ALERT: float = 2.0
    ANOMALY_SIGMA_CRITICAL: float = 3.0
    ANOMALY_MIN_DATA_POINTS: int = 8                  # Need ≥ 8 history points before flagging
    ANOMALY_DEDUP_HOURS: int = 72                     # No duplicate flag within 72h

    # ── KPI ────────────────────────────────────────────────────────────────────
    KPI_COMPUTATION_INTERVAL_MINUTES: int = 60
    ANOMALY_CHECK_INTERVAL_MINUTES: int = 60

    # ── Report scheduling ──────────────────────────────────────────────────────
    BOARD_PACK_DAY_OF_MONTH: int = 5                  # Auto-generate on 5th of each month
    INVESTOR_REPORT_DAY_OF_MONTH: int = 7
    FOUNDER_PULSE_HOUR_IST: int = 8                   # 8:00 AM IST daily

    # ── Delivery ───────────────────────────────────────────────────────────────
    SLACK_WEBHOOK_URL: str = ""
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    WHATSAPP_API_URL: str = ""
    WHATSAPP_API_TOKEN: str = ""

    # ── Recipients ─────────────────────────────────────────────────────────────
    FOUNDER_EMAIL: str = ""
    FOUNDER_WHATSAPP: str = ""
    CFO_EMAIL: str = ""
    BOARD_EMAILS: List[str] = []
    INVESTOR_EMAILS: List[str] = []
    FINANCE_TEAM_EMAILS: List[str] = []

    # ── Storage ────────────────────────────────────────────────────────────────
    REPORT_STORAGE_BACKEND: str = "local"            # local | s3 | gcs
    REPORT_STORAGE_PATH: str = "/tmp/reporting_ai/reports"
    S3_BUCKET: str = ""
    GCS_BUCKET: str = ""

    # ── Feature flags ──────────────────────────────────────────────────────────
    ENABLE_PREDICTIVE_FORECASTING: bool = False       # Phase 3
    ENABLE_SCENARIO_MODELLING: bool = False           # Phase 3
    ENABLE_BENCHMARK_INTELLIGENCE: bool = False       # Phase 3
    ENABLE_MULTI_ENTITY: bool = False                 # Phase 3
    COMPLIANCE_AI_BASE_URL: str = ""                  # If set, fetch compliance score


@lru_cache
def get_settings() -> Settings:
    return Settings()

settings = get_settings()
