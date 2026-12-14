"""Authentication and account security tests."""

from datetime import UTC, datetime, timedelta

import jwt

from app.config import settings


def register(client, email="person@example.com", password="password123"):
    """Register one test account."""
    return client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "display_name": "Test Person"},
    )


def auth_headers(token):
    """Build an authorization header."""
    return {"Authorization": f"Bearer {token}"}


def test_register_duplicate_login_and_me(client):
    """Registration, duplicate detection, login and /me work."""
    first = register(client)
    assert first.status_code == 201
    assert first.json()["token_type"] == "bearer"

    duplicate = register(client)
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "EMAIL_TAKEN"

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "  PERSON@example.com ", "password": "password123"},
    )
    assert login.status_code == 200

    me = client.get(
        "/api/v1/auth/me",
        headers=auth_headers(login.json()["access_token"]),
    )
    assert me.status_code == 200
    assert me.json()["email"] == "person@example.com"


def test_login_failure_is_generic(client):
    """Unknown emails and wrong passwords use the generic code."""
    unknown = client.post(
        "/api/v1/auth/login",
        json={"email": "unknown@example.com", "password": "password123"},
    )
    assert unknown.status_code == 401
    assert unknown.json()["error"]["code"] == "INVALID_CREDENTIALS"

    register(client)
    wrong = client.post(
        "/api/v1/auth/login",
        json={"email": "person@example.com", "password": "wrongpass"},
    )
    assert wrong.status_code == 401
    assert wrong.json()["error"]["code"] == "INVALID_CREDENTIALS"


def test_wrong_type_expired_and_valid_access_tokens(client):
    """Wrong or expired access tokens are rejected."""
    registered = register(client)
    access = registered.json()["access_token"]

    wrong_type = jwt.encode(
        {
            "sub": "1",
            "iat": datetime.now(UTC),
            "exp": datetime.now(UTC) + timedelta(minutes=5),
            "typ": "refresh",
        },
        settings.secret_key,
        algorithm="HS256",
    )
    assert client.get(
        "/api/v1/auth/me", headers=auth_headers(wrong_type)
    ).status_code == 401

    expired = jwt.encode(
        {
            "sub": "1",
            "iat": datetime.now(UTC) - timedelta(minutes=10),
            "exp": datetime.now(UTC) - timedelta(minutes=1),
            "typ": "access",
        },
        settings.secret_key,
        algorithm="HS256",
    )
    assert client.get(
        "/api/v1/auth/me", headers=auth_headers(expired)
    ).status_code == 401

    assert client.get(
        "/api/v1/auth/me", headers=auth_headers(access)
    ).status_code == 200


def test_refresh_rotation_reuse_and_logout(client):
    """Refresh tokens rotate and reuse revokes every token."""
    registered = register(client)
    old_refresh = registered.json()["refresh_token"]

    first = client.post(
        "/api/v1/auth/refresh", json={"refresh_token": old_refresh}
    )
    assert first.status_code == 200
    new_refresh = first.json()["refresh_token"]
    assert new_refresh != old_refresh

    reuse = client.post(
        "/api/v1/auth/refresh", json={"refresh_token": old_refresh}
    )
    assert reuse.status_code == 401

    assert client.post(
        "/api/v1/auth/refresh", json={"refresh_token": new_refresh}
    ).status_code == 401

    logout = client.post(
        "/api/v1/auth/logout", json={"refresh_token": "unknown-token"}
    )
    assert logout.status_code == 204


def test_change_password_revokes_refresh_tokens(client):
    """Changing the password invalidates existing refresh tokens."""
    registered = register(client)
    access = registered.json()["access_token"]
    refresh = registered.json()["refresh_token"]

    changed = client.post(
        "/api/v1/auth/change-password",
        headers=auth_headers(access),
        json={"current_password": "password123", "new_password": "newpassword456"},
    )
    assert changed.status_code == 204

    login_old = client.post(
        "/api/v1/auth/login",
        json={"email": "person@example.com", "password": "password123"},
    )
    assert login_old.status_code == 401

    login_new = client.post(
        "/api/v1/auth/login",
        json={"email": "person@example.com", "password": "newpassword456"},
    )
    assert login_new.status_code == 200

    old_refresh = client.post(
        "/api/v1/auth/refresh", json={"refresh_token": refresh}
    )
    assert old_refresh.status_code == 401

    old_access = client.get(
        "/api/v1/auth/me",
        headers=auth_headers(access),
    )
    assert old_access.status_code == 401


def test_account_export_and_delete(client):
    """Account export returns ZIP data and password deletion removes the account."""
    registered = register(client)
    access = registered.json()["access_token"]

    exported = client.get(
        "/api/v1/account/export",
        headers=auth_headers(access),
    )
    assert exported.status_code == 200
    assert exported.headers["content-type"].startswith("application/zip")
    assert exported.content.startswith(b"PK")

    deleted = client.request(
        "DELETE",
        "/api/v1/account",
        headers=auth_headers(access),
        json={"password": "password123"},
    )
    assert deleted.status_code == 204
    assert client.get(
        "/api/v1/auth/me", headers=auth_headers(access)
    ).status_code == 401
