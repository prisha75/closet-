"""SQLAlchemy database setup and UTC datetime handling."""

from collections.abc import Iterator
from datetime import UTC, datetime

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool
from sqlalchemy.types import DateTime, TypeDecorator

from app.config import settings


class UTCDateTime(TypeDecorator[datetime]):
    """Store datetimes in UTC and always return timezone-aware UTC values."""

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: object) -> datetime | None:
        """Convert a bound datetime to naive UTC for storage."""
        if value is None:
            return None
        if value.tzinfo is None:
            value = value.replace(tzinfo=UTC)
        return value.astimezone(UTC).replace(tzinfo=None)

    def process_result_value(self, value: datetime | None, dialect: object) -> datetime | None:
        """Attach timezone UTC to all returned database values."""
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)


class Base(DeclarativeBase):
    """Declarative base for ClosetMuse models."""


is_sqlite = settings.resolved_database_url.startswith("sqlite")
engine = create_engine(
    settings.resolved_database_url,
    poolclass=StaticPool if ":memory:" in settings.resolved_database_url else None,
    connect_args={"check_same_thread": False} if is_sqlite else {},
)


@event.listens_for(Engine, "connect")
def set_sqlite_pragmas(dbapi_connection: object, connection_record: object) -> None:
    """Enable SQLite foreign keys and WAL for every connection."""
    if not dbapi_connection.__class__.__module__.startswith("sqlite"):
        return
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def get_db() -> Iterator[Session]:
    """Yield one database session and close it after the request."""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
