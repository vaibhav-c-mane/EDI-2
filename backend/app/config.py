"""Application configuration loaded from the project-root .env file."""
import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
# The single .env file lives in the project root (see .env.example).
load_dotenv(PROJECT_ROOT / ".env")
# Optional fallback: backend/.env (values already set above are NOT overridden).
load_dotenv(PROJECT_ROOT / "backend" / ".env")


class Settings:
    APP_NAME: str = "AI-Based Predictive Healthcare Resource Allocation and Demand Forecasting System"
    APP_VERSION: str = "2.0.0-endsem"
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        "postgresql+psycopg2://healthcare_user:healthcare_pass@localhost:5432/healthcare_db",
    )
    CORS_ORIGINS: list[str] = [
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
        ).split(",")
        if origin.strip()
    ]


settings = Settings()
