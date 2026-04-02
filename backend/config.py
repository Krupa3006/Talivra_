import os
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """
    Application configuration from environment variables.
    """
    # ──── App Settings ────
    APP_NAME: str = "Talivra"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True
    APP_HOST: str = "0.0.0.0"
    APP_PORT: int = 8000
    
    # ──── Supabase Config ────
    SUPABASE_URL: str = "https://your-project.supabase.co"
    SUPABASE_KEY: str = "your-supabase-anon-key"
    SUPABASE_SERVICE_KEY: str = "your-supabase-service-key"
    SUPABASE_DB_URL: str = "postgresql://postgres:password@localhost:5432/talivra"
    
    # ──── LLM API Keys ────
    GROQ_API_KEY: str = "your-groq-api-key"
    
    # ──── JWT & Security ────
    SECRET_KEY: str = "your-secret-key-change-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    
    # ──── Paths ────
    UPLOAD_DIR: str = "./uploads"
    
    # ──── Feature Flags ────
    ENABLE_EMAIL_NOTIFICATIONS: bool = False
    ENABLE_PUSH_NOTIFICATIONS: bool = False
    ENABLE_JOB_SCHEDULER: bool = False  # Set to True when ready
    
    # ──── Background Job Config ────
    JOB_SCAN_INTERVAL_HOURS: int = 3
    BATCH_PROCESS_MATCHES: bool = True
    
    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
