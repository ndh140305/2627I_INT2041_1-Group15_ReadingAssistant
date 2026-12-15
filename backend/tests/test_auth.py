from __future__ import annotations

from sqlalchemy import select

from app.models import Log, User


def test_register_login_me(client) -> None:
    body = client.post(
        "/api/auth/register",
        json={"email": "Alice@Example.com", "password": "password123", "display_name": "Alice"},
    ).json()
    assert body["user"]["email"] == "alice@example.com"
    assert "password_hash" not in body["user"]

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"})
    assert me.status_code == 200
    assert me.json()["email"] == "alice@example.com"

    login = client.post(
        "/api/auth/login", json={"email": "alice@example.com", "password": "password123"}
    )
    assert login.status_code == 200
    assert login.json()["access_token"]


def test_register_duplicate_email_conflict(client) -> None:
    client.post("/api/auth/register", json={"email": "dup@example.com", "password": "password123"})
    response = client.post(
        "/api/auth/register", json={"email": "dup@example.com", "password": "password123"}
    )
    assert response.status_code == 409


def test_login_wrong_password(client) -> None:
    client.post("/api/auth/register", json={"email": "bob@example.com", "password": "password123"})
    response = client.post(
        "/api/auth/login", json={"email": "bob@example.com", "password": "wrongpass1"}
    )
    assert response.status_code == 401


def test_refresh_rotation_and_reuse_revokes_all(client, db) -> None:
    client.post(
        "/api/auth/register", json={"email": "carol@example.com", "password": "password123"}
    )
    login = client.post(
        "/api/auth/login", json={"email": "carol@example.com", "password": "password123"}
    )
    assert login.status_code == 200
    old_cookie = client.cookies.get("refresh_token")
    assert old_cookie is not None

    # first refresh rotates the token
    refreshed = client.post("/api/auth/refresh")
    assert refreshed.status_code == 200
    new_cookie = client.cookies.get("refresh_token")
    assert new_cookie != old_cookie

    # replay the OLD rotated token -> 401 and all tokens revoked
    client.cookies.set("refresh_token", old_cookie)
    reuse = client.post("/api/auth/refresh")
    assert reuse.status_code == 401

    again = client.post("/api/auth/refresh")
    assert again.status_code == 401


def test_logout_revokes_refresh(client) -> None:
    client.post("/api/auth/register", json={"email": "dave@example.com", "password": "password123"})
    login = client.post(
        "/api/auth/login", json={"email": "dave@example.com", "password": "password123"}
    )
    assert login.status_code == 200
    assert client.post("/api/auth/logout").status_code == 204
    # refresh cookie cleared -> refresh fails
    assert client.post("/api/auth/refresh").status_code == 401


def test_login_rate_limit_ignores_spoofed_forwarded_for(client) -> None:
    """FIX-09: varying X-Forwarded-For must not reset the limiter bucket."""
    client.post(
        "/api/auth/register", json={"email": "spoof@example.com", "password": "password123"}
    )
    statuses = []
    for index in range(6):
        response = client.post(
            "/api/auth/login",
            json={"email": "spoof@example.com", "password": "wrongpass1"},
            headers={"X-Forwarded-For": f"10.0.0.{index}"},
        )
        statuses.append(response.status_code)
    assert statuses[-1] == 429


def test_audit_log_no_secrets(client, db) -> None:
    client.post("/api/auth/register", json={"email": "erin@example.com", "password": "password123"})
    client.post("/api/auth/login", json={"email": "erin@example.com", "password": "wrongpass1"})
    rows = db.scalars(select(Log)).all()
    assert any(row.message == "auth.login.failed" for row in rows)
    for row in rows:
        dumped = str(row.meta or {})
        assert "password" not in dumped.lower()
        assert "token" not in dumped.lower()
    user = db.scalar(select(User).where(User.email == "erin@example.com"))
    assert user is not None
    assert "$argon2" in user.password_hash
