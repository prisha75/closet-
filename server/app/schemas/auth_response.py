"""Pydantic response schemas for authentication."""

from datetime import datetime

from app.schemas.common import ORMModel


class UserResponse(ORMModel):
    """Public user fields."""

    id: int
    email: str
    display_name: str | None
    is_active: bool
    created_at: datetime


class AuthResponse(ORMModel):
    """Access and refresh token pair."""

    user: UserResponse
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
