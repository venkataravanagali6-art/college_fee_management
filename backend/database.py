"""MySQL database configuration and SQLAlchemy session management."""

import os
from pathlib import Path
from typing import Generator, List, Tuple
from urllib.parse import quote_plus

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

# Resolve directories so .env is found whether running from root or backend/
BACKEND_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BACKEND_DIR.parent

load_dotenv(dotenv_path=PROJECT_ROOT / ".env")
load_dotenv(dotenv_path=BACKEND_DIR / ".env")


def parse_bool(value: str, default: bool = False) -> bool:
    """Convert string environment values into booleans."""
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def get_cors_origins() -> List[str]:
    """Read allowed frontend CORS origins from environment variables."""
    raw_origins = os.getenv(
        "BACKEND_CORS_ORIGINS",
        "http://localhost:5500,http://127.0.0.1:5500,http://localhost:3000,http://127.0.0.1:3000",
    )
    return [origin.strip() for origin in raw_origins.split(",") if origin.strip()]


def build_database_url() -> str:
    """Build the MySQL SQLAlchemy URL strictly from .env variables."""
    explicit_url = os.getenv("DATABASE_URL", "").strip()
    if explicit_url:
        return explicit_url

    host = os.getenv("MYSQL_HOST", "localhost")
    port = os.getenv("MYSQL_PORT", "3306")
    db_name = os.getenv("MYSQL_DB", "college_fee_db")
    user = quote_plus(os.getenv("MYSQL_USER", "root"))
    password = quote_plus(os.getenv("MYSQL_PASSWORD", ""))

    return f"mysql+pymysql://{user}:{password}@{host}:{port}/{db_name}?charset=utf8mb4"


DATABASE_URL = build_database_url()

_is_vercel = parse_bool(os.getenv("VERCEL", "false"), default=False)
_engine_kwargs = {
    "pool_pre_ping": True,
    "pool_recycle": 3600,
    "pool_size": 2 if _is_vercel else 5,
    "max_overflow": 3 if _is_vercel else 10,
}

# Optional SSL support for cloud MySQL hosts (e.g. Aiven, TiDB Cloud, Railway)
if parse_bool(os.getenv("MYSQL_SSL", "false"), default=False):
    _engine_kwargs["connect_args"] = {"ssl": {"ssl_disabled": False}}

engine = create_engine(DATABASE_URL, **_engine_kwargs)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    """Declarative base class inherited by all ORM models."""

    pass


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that yields a database session and closes it safely."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create all MySQL tables registered on Base.metadata and add missing columns."""
    import models  # noqa: F401  Ensure all models are registered before create_all
    from sqlalchemy import inspect

    Base.metadata.create_all(bind=engine)

    # Safely add new college bank/UPI columns on existing databases
    inspector = inspect(engine)
    if "colleges" in inspector.get_table_names():
        existing_cols = {col["name"] for col in inspector.get_columns("colleges")}
        new_cols = {
            "upi_id": "VARCHAR(120) NULL",
            "bank_name": "VARCHAR(150) NULL",
            "bank_account_name": "VARCHAR(150) NULL",
            "bank_account_number": "VARCHAR(50) NULL",
            "bank_ifsc": "VARCHAR(20) NULL",
        }
        with engine.begin() as conn:
            for col_name, col_type in new_cols.items():
                if col_name not in existing_cols:
                    conn.execute(text(f"ALTER TABLE colleges ADD COLUMN {col_name} {col_type}"))


def check_database_connection() -> Tuple[bool, str]:
    """Verify MySQL connectivity using a lightweight SELECT 1 query."""
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True, "MySQL connection successful."
    except Exception as exc:
        return False, f"MySQL connection failed: {exc}"
