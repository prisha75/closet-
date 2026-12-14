"""FastAPI dependencies."""

from typing import Annotated

import jwt
from fastapi import Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.security import decode_access_token


def get_current_user(
    authorization: Annotated[str | None, Header()] = None,
    db: Annotated[Session, Depends(get_db)] = None,
) -> User:
    """Resolve and return the active user from a bearer access token."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="INVALID_CREDENTIALS")
    token = authorization.removeprefix("Bearer ").strip()
    try:
        payload = decode_access_token(token)
        user_id = int(str(payload["sub"]))
    except (jwt.InvalidTokenError, ValueError, KeyError, TypeError):
        raise HTTPException(status_code=401, detail="INVALID_CREDENTIALS") from None
    user = db.execute(select(User).where(User.id == user_id)).scalar_one_or_none()
    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="INVALID_CREDENTIALS")
    token_password_version = payload.get("pwdv")
    if token_password_version is None:
        raise HTTPException(status_code=401, detail="INVALID_CREDENTIALS")
    if int(str(token_password_version)) != user.password_version:
        raise HTTPException(status_code=401, detail="INVALID_CREDENTIALS")
    return user
