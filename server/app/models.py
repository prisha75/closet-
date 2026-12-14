"""SQLAlchemy 2.0 database models."""

from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, UTCDateTime


def utc_now() -> datetime:
    """Return the current timezone-aware UTC datetime."""
    return datetime.now(UTC)


class User(Base):
    """A ClosetMuse account."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(Text)
    display_name: Mapped[str | None] = mapped_column(String(60))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    password_changed_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)
    password_version: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)

    refresh_tokens: Mapped[list["RefreshToken"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    preferences: Mapped["Preference | None"] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    items: Mapped[list["Item"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    outfits: Mapped[list["Outfit"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    wear_logs: Mapped[list["WearLog"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class RefreshToken(Base):
    """A hashed, refreshable login token."""

    __tablename__ = "refresh_tokens"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime)
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)

    user: Mapped["User"] = relationship(back_populates="refresh_tokens")


class Preference(Base):
    """Validated JSON preferences for one user."""

    __tablename__ = "preferences"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    data: Mapped[dict[str, Any]] = mapped_column(JSON)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now, onupdate=utc_now)

    user: Mapped["User"] = relationship(back_populates="preferences")


class Item(Base):
    """A user's uploaded clothing item."""

    __tablename__ = "items"
    __table_args__ = (
        CheckConstraint("formality >= 1 AND formality <= 5", name="ck_items_formality"),
        CheckConstraint("warmth >= 1 AND warmth <= 5", name="ck_items_warmth"),
        UniqueConstraint("user_id", "client_ref", name="uq_items_user_client_ref"),
        Index("ix_items_user_category", "user_id", "category"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    client_ref: Mapped[str | None] = mapped_column(String(64))
    image_path: Mapped[str] = mapped_column(String)
    thumb_path: Mapped[str] = mapped_column(String)
    category: Mapped[str] = mapped_column(String)
    sub_type: Mapped[str] = mapped_column(String)
    main_colour: Mapped[str] = mapped_column(String)
    secondary_colour: Mapped[str | None] = mapped_column(String)
    pattern: Mapped[str] = mapped_column(String)
    formality: Mapped[int] = mapped_column(Integer)
    season: Mapped[list[str]] = mapped_column(JSON)
    warmth: Mapped[int] = mapped_column(Integer)
    waterproof: Mapped[bool] = mapped_column(Boolean, default=False)
    metal_tone: Mapped[str | None] = mapped_column(String)
    in_laundry: Mapped[bool] = mapped_column(Boolean, default=False)
    notes: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now, onupdate=utc_now)

    user: Mapped["User"] = relationship(back_populates="items")


class Outfit(Base):
    """A saved outfit."""

    __tablename__ = "outfits"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str | None] = mapped_column(String(80))
    occasion: Mapped[str] = mapped_column(String)
    weather_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    score: Mapped[float | None] = mapped_column(Float)
    explanation: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)

    user: Mapped["User"] = relationship(back_populates="outfits")
    outfit_items: Mapped[list["OutfitItem"]] = relationship(
        back_populates="outfit", cascade="all, delete-orphan"
    )


class OutfitItem(Base):
    """A composite-key association from outfit to item."""

    __tablename__ = "outfit_items"

    outfit_id: Mapped[int] = mapped_column(
        ForeignKey("outfits.id", ondelete="CASCADE"), primary_key=True
    )
    item_id: Mapped[int] = mapped_column(
        ForeignKey("items.id", ondelete="CASCADE"), primary_key=True
    )
    slot: Mapped[str] = mapped_column(String)

    outfit: Mapped["Outfit"] = relationship(back_populates="outfit_items")


class WearLog(Base):
    """A recorded date on which an outfit or item was worn."""

    __tablename__ = "wear_logs"
    __table_args__ = (Index("ix_wear_logs_user_worn", "user_id", "worn_on"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    outfit_id: Mapped[int | None] = mapped_column(ForeignKey("outfits.id", ondelete="SET NULL"))
    worn_on: Mapped[date] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)

    user: Mapped["User"] = relationship(back_populates="wear_logs")
    wear_log_items: Mapped[list["WearLogItem"]] = relationship(
        back_populates="wear_log", cascade="all, delete-orphan"
    )


class WearLogItem(Base):
    """A composite-key association from wear log to item."""

    __tablename__ = "wear_log_items"

    wear_log_id: Mapped[int] = mapped_column(
        ForeignKey("wear_logs.id", ondelete="CASCADE"), primary_key=True
    )
    item_id: Mapped[int] = mapped_column(
        ForeignKey("items.id", ondelete="CASCADE"), primary_key=True
    )

    wear_log: Mapped["WearLog"] = relationship(back_populates="wear_log_items")
