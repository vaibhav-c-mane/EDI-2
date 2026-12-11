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


    # Authentication. Set a long random SECRET_KEY in production (.env or host settings).
    SECRET_KEY: str = os.getenv("SECRET_KEY", "dev-only-change-me")
    TOKEN_HOURS: int = int(os.getenv("TOKEN_HOURS", "12"))
    AUTH_ENABLED: bool = os.getenv("AUTH_ENABLED", "true").lower() != "false"
    ADMIN_USERNAME: str = os.getenv("ADMIN_USERNAME", "admin")
    ADMIN_PASSWORD: str = os.getenv("ADMIN_PASSWORD", "admin123")
    # Ready-made staff and viewer logins so every role can be tried. Created only if the username
    # does not exist yet; set DEMO_ACCOUNTS=false (or your own passwords) before going public.
    DEMO_ACCOUNTS: bool = os.getenv("DEMO_ACCOUNTS", "true").lower() != "false"
    STAFF_USERNAME: str = os.getenv("STAFF_USERNAME", "staff")
    STAFF_PASSWORD: str = os.getenv("STAFF_PASSWORD", "staff123")
    VIEWER_USERNAME: str = os.getenv("VIEWER_USERNAME", "viewer")
    VIEWER_PASSWORD: str = os.getenv("VIEWER_PASSWORD", "viewer123")


settings = Settings()
