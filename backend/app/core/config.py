"""Application configuration loaded from environment variables."""

import os
from pathlib import Path
from typing import List
from urllib.parse import quote_plus

from dotenv import load_dotenv

# Resolve project root (<root>/backend/app/core/config.py -> parents[3] is <root>)
BASE_DIR = Path(__file__).resolve().parents[3]
BACKEND_DIR = Path(__file__).resolve().parents[2]

# Load .env from project root or backend folder without overriding system env vars
load_dotenv(dotenv_path=BASE_DIR / ".env")
load_dotenv(dotenv_path=BACKEND_DIR / ".env")


def _parse_bool(value: str, default: bool = False) -> bool:
    """Convert common truthy strings from env vars into a boolean."""
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _parse_cors_origins(value: str) -> List[str]:
    """Parse a comma-separated CORS origins string into a list of origins."""
    if not value:
        return []
    return [origin.strip() for origin in value.split(",") if origin.strip()]


class Settings:
    """Centralized settings loaded strictly from environment variables."""

    def __init__(self) -> None:
        # Application
        self.APP_NAME: str = os.getenv(
            "APP_NAME", "Multi-College Smart Fee Payment System"
        )
        self.APP_VERSION: str = os.getenv("APP_VERSION", "0.1.0")
        self.APP_ENV: str = os.getenv("APP_ENV", "development")
        self.DEBUG: bool = _parse_bool(os.getenv("DEBUG", "true"), default=True)
        self.API_V1_PREFIX: str = os.getenv("API_V1_PREFIX", "/api/v1")
        self.BACKEND_CORS_ORIGINS: List[str] = _parse_cors_origins(
            os.getenv(
                "BACKEND_CORS_ORIGINS",
                "http://localhost:5500,http://127.0.0.1:5500",
            )
        )

        # MySQL
        self.MYSQL_HOST: str = os.getenv("MYSQL_HOST", "localhost")
        self.MYSQL_PORT: str = os.getenv("MYSQL_PORT", "3306")
        self.MYSQL_DB: str = os.getenv("MYSQL_DB", "college_fee_db")
        self.MYSQL_USER: str = os.getenv("MYSQL_USER", "root")
        self.MYSQL_PASSWORD: str = os.getenv("MYSQL_PASSWORD", "")
        self._raw_database_url: str = os.getenv("DATABASE_URL", "").strip()

        # Authentication (JWT) - placeholders read from env in Phase 2+
        self.JWT_SECRET_KEY: str = os.getenv("JWT_SECRET_KEY", "")
        self.JWT_ALGORITHM: str = os.getenv("JWT_ALGORITHM", "HS256")
        self.ACCESS_TOKEN_EXPIRE_MINUTES: int = int(
            os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60")
        )

        # Razorpay - read from env when payment service is implemented
        self.RAZORPAY_KEY_ID: str = os.getenv("RAZORPAY_KEY_ID", "")
        self.RAZORPAY_KEY_SECRET: str = os.getenv("RAZORPAY_KEY_SECRET", "")
        self.RAZORPAY_WEBHOOK_SECRET: str = os.getenv("RAZORPAY_WEBHOOK_SECRET", "")

        # SMTP Email - read from env when email service is implemented
        self.SMTP_HOST: str = os.getenv("SMTP_HOST", "")
        self.SMTP_PORT: int = int(os.getenv("SMTP_PORT", "587"))
        self.SMTP_USER: str = os.getenv("SMTP_USER", "")
        self.SMTP_PASSWORD: str = os.getenv("SMTP_PASSWORD", "")
        self.SMTP_FROM_EMAIL: str = os.getenv("SMTP_FROM_EMAIL", "")
        self.SMTP_FROM_NAME: str = os.getenv(
            "SMTP_FROM_NAME", "College Fee E-Receipt System"
        )
        self.SMTP_USE_TLS: bool = _parse_bool(
            os.getenv("SMTP_USE_TLS", "true"), default=True
        )

        # PDF Receipts output directory
        receipts_dir = os.getenv("RECEIPTS_DIR", "backend/receipts")
        receipts_path = Path(receipts_dir)
        if not receipts_path.is_absolute():
            receipts_path = BASE_DIR / receipts_path
        self.RECEIPTS_DIR: Path = receipts_path

    @property
    def SQLALCHEMY_DATABASE_URI(self) -> str:
        """Build or return the MySQL SQLAlchemy connection URI."""
        if self._raw_database_url:
            return self._raw_database_url

        encoded_user = quote_plus(self.MYSQL_USER)
        encoded_password = quote_plus(self.MYSQL_PASSWORD)
        return (
            f"mysql+pymysql://{encoded_user}:{encoded_password}"
            f"@{self.MYSQL_HOST}:{self.MYSQL_PORT}/{self.MYSQL_DB}?charset=utf8mb4"
        )


settings = Settings()
