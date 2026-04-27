import os
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
    SQLITE_URL: str = "sqlite+aiosqlite:///./reporting_ai.db"
    REDIS_URL: str = os.getenv("REDIS_URL", "")  # Optional; in-memory fallback used if empty

    class Config:
        env_file = ".env"

settings = Settings()
