"""SQLAlchemy declarative base for MySQL ORM models."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Base class for all database models."""

    pass


# Note: Database models (College, User, FeeStructure, Payment, Receipt)
# will be imported here in Phase 2 so Alembic and metadata.create_all discover them.
