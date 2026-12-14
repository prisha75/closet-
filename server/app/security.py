"""Password hashing and token helpers."""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from app.config import settings

password_hasher = PasswordHasher()
dummy_password_hash = password_hasher.hash(
    "closetmuse-dummy-password-" + secrets.token_hex(16)
)


def normalize_email(email: str) -> str:
    """Normalize an email address for storage and lookup."""
    return email.strip().lower()


def hash_password(password: str) -> str:
    """Hash a password with Argon2."""
    return password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a password without leaking why verification failed."""
    try:
        return password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, ValueError):
        return False


def verify_password_timing_safe(password: str, password_hash: str | None) -> bool:
    """Verify a real hash or a dummy hash when the account is unknown."""
    return verify_password(password, password_hash or dummy_password_hash)


def create_access_token(
    user_id: int,
    password_version: int,
) -> tuple[str, int]:
    """Create an HS256 access token and return it with its lifetime."""
    minutes = settings.access_token_minutes
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(minutes=minutes),
        "typ": "access",
        "pwdv": password_version,
    }
    return jwt.encode(payload, settings.secret_key, algorithm="HS256"), minutes * 60


def create_refresh_token_value() -> str:
    """Create a cryptographically secure refresh token value."""
    return secrets.token_urlsafe(48)


def hash_refresh_token(token: str) -> str:
    """Hash a refresh token with SHA-256 for database storage."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def decode_access_token(token: str) -> dict[str, object]:
    """Decode an access token and reject wrong token types."""
    payload = jwt.decode(
        token,
        settings.secret_key,
        algorithms=["HS256"],
        options={"require": ["sub", "iat", "exp", "typ"]},
    )
    if payload.get("typ") != "access":
        raise jwt.InvalidTokenError("Wrong token type")
    return payload


def create_image_token(user_id: int, item_id: int, lifetime_seconds: int = 3600) -> str:
    """Create a short-lived signed image URL token."""
    now = datetime.now(UTC)
    payload = {
        "typ": "img",
        "uid": str(user_id),
        "iid": str(item_id),
        "iat": now,
        "exp": now + timedelta(seconds=lifetime_seconds),
    }
    return jwt.encode(payload, settings.secret_key, algorithm="HS256")


def decode_image_token(token: str, item_id: int, user_id: int) -> None:
    """Validate the type, item and owner encoded in an image token."""
    payload = jwt.decode(
        token,
        settings.secret_key,
        algorithms=["HS256"],
        options={"require": ["typ", "uid", "iid", "exp"]},
    )
    if payload.get("typ") != "img":
        raise jwt.InvalidTokenError("Wrong token type")
    if str(payload.get("iid")) != str(item_id) or str(payload.get("uid")) != str(user_id):
        raise jwt.InvalidTokenError("Wrong image scope")
