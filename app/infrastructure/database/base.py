"""Base declarativa única do ORM.

Todo model em `models/` herda daqui; o `Base.metadata` é o que o Alembic compara
no `--autogenerate` (ver `migrations/env.py`).
"""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """SQLAlchemy 2.0 declarative base. Models inherit from this."""
