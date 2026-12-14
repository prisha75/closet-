"""Authentication endpoints."""

from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.deps import get_current_user
from app.models import RefreshToken, User
from app.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    RegisterRequest,
)
from app.schemas.auth_response import AuthResponse, UserResponse
from app.security import (
    create_access_token,
    create_refresh_token_value,
    hash_password,
    hash_refresh_token,
    normalize_email,
    verify_password,
    verify_password_timing_safe,
)

limiter = Limiter(
    key_func=get_remote_address,
    enabled=settings.app_env != "test",
)
router = APIRouter(prefix="/auth", tags=["auth"])


def issue_auth_pair(db: Session, user: User) -> dict[str, object]:
    """Issue an access token and a newly stored refresh token."""
    access_token, expires_in = create_access_token(user.id, user.password_version)
    refresh_value = create_refresh_token_value()
    refresh_row = RefreshToken(
        user_id=user.id,
        token_hash=hash_refresh_token(refresh_value),
        expires_at=datetime.now(UTC) + timedelta(days=settings.refresh_token_days),
    )
    db.add(refresh_row)
    return {
        "user": user,
        "access_token": access_token,
        "refresh_token": refresh_value,
        "token_type": "bearer",
        "expires_in": expires_in,
    }


@router.post("/register", status_code=status.HTTP_201_CREATED, response_model=AuthResponse)
@limiter.limit("5/hour")
def register(
    request: Request,
    payload: RegisterRequest,
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    """Register a new account and issue login tokens."""
    email = normalize_email(str(payload.email))
    existing = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(status_code=409, detail="EMAIL_TAKEN")

    user = User(
        email=email,
        password_hash=hash_password(payload.password),
        display_name=payload.display_name,
        is_active=True,
    )
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="EMAIL_TAKEN") from None

    result = issue_auth_pair(db, user)
    db.commit()
    db.refresh(user)
    return result


@router.post("/login", response_model=AuthResponse)
@limiter.limit("5/minute")
def login(
    request: Request,
    payload: LoginRequest,
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    """Log in with generic failures for unknown emails and wrong passwords."""
    email = normalize_email(str(payload.email))
    user = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
    if user is None:
        verify_password_timing_safe(payload.password, None)
        raise HTTPException(status_code=401, detail="INVALID_CREDENTIALS")
    if not user.is_active or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="INVALID_CREDENTIALS")

    result = issue_auth_pair(db, user)
    db.commit()
    db.refresh(user)
    return result


@router.post("/refresh", response_model=AuthResponse)
@limiter.limit("30/hour")
def refresh(
    request: Request,
    payload: RefreshRequest,
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, object]:
    """Rotate one refresh token and revoke all reuse detected."""
    token_hash = hash_refresh_token(payload.refresh_token)
    row = db.execute(
        select(RefreshToken).where(RefreshToken.token_hash == token_hash)
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=401, detail="INVALID_REFRESH_TOKEN")

    if row.revoked_at is not None:
        for token_row in db.execute(
            select(RefreshToken).where(RefreshToken.user_id == row.user_id)
        ).scalars():
            if token_row.revoked_at is None:
                token_row.revoked_at = datetime.now(UTC)
        db.commit()
        raise HTTPException(status_code=401, detail="INVALID_REFRESH_TOKEN")

    if row.expires_at <= datetime.now(UTC):
        row.revoked_at = datetime.now(UTC)
        db.commit()
        raise HTTPException(status_code=401, detail="INVALID_REFRESH_TOKEN")

    row.revoked_at = datetime.now(UTC)
    user = db.get(User, row.user_id)
    if user is None or not user.is_active:
        db.commit()
        raise HTTPException(status_code=401, detail="INVALID_REFRESH_TOKEN")

    result = issue_auth_pair(db, user)
    db.commit()
    db.refresh(user)
    return result


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    payload: LogoutRequest,
    db: Annotated[Session, Depends(get_db)],
) -> None:
    """Idempotently revoke a refresh token."""
    token_hash = hash_refresh_token(payload.refresh_token)
    row = db.execute(
        select(RefreshToken).where(RefreshToken.token_hash == token_hash)
    ).scalar_one_or_none()
    if row is not None and row.revoked_at is None:
        row.revoked_at = datetime.now(UTC)
        db.commit()
    return None


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    payload: ChangePasswordRequest,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> None:
    """Change a password and revoke every refresh token."""
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status_code=401, detail="INVALID_CREDENTIALS")
    user.password_hash = hash_password(payload.new_password)
    user.password_changed_at = datetime.now(UTC)
    user.password_version += 1
    for row in db.execute(
        select(RefreshToken).where(RefreshToken.user_id == user.id)
    ).scalars():
        if row.revoked_at is None:
            row.revoked_at = datetime.now(UTC)
    db.commit()
    return None


@router.get("/me", response_model=UserResponse)
def me(user: Annotated[User, Depends(get_current_user)]) -> User:
    """Return the signed-in user."""
    return user
