"""
Application settings loaded from environment variables.
Multi-user system — auth is DB-backed.
"""

import os
from pathlib import Path
from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # --- Project Paths ---
    BASE_DIR: Path = Path(__file__).resolve().parent.parent.parent
    UPLOAD_DIR: str = "uploads"
    FAISS_DIR: str = "faiss_indices"

    # --- JWT ---
    JWT_SECRET_KEY: str = "change-this-to-a-strong-secret-key-in-production"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRY_MINUTES: int = 1440  # 24 hours

    # --- Database ---
    DATABASE_URL: str = "sqlite:///./data.db"

    # --- Groq LLM ---
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "llama-3.3-70b-versatile"

    # --- Google Sheets ---
    GOOGLE_CREDENTIALS_FILE: str = "gs-credentials.json"

    # --- Email (SMTP) ---
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASS: str = ""
    SMTP_FROM: str = ""

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"

    @property
    def upload_path(self) -> Path:
        p = self.BASE_DIR / self.UPLOAD_DIR
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def faiss_path(self) -> Path:
        p = self.BASE_DIR / self.FAISS_DIR
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def google_creds_path(self) -> Path:
        return self.BASE_DIR / self.GOOGLE_CREDENTIALS_FILE


@lru_cache()
def get_settings() -> Settings:
    return Settings()
