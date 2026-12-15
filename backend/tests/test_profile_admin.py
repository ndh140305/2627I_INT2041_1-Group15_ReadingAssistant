"""API tests for profile update and admin endpoints."""

from __future__ import annotations

from sqlalchemy import select
from tests.conftest import auth_headers, register

from app.models import User, UserRole


def test_profile_get_and_update(client) -> None:
    token = register(client, "prof@example.com")["access_token"]
    headers = auth_headers(token)

    got = client.get("/api/me/profile", headers=headers)
    assert got.status_code == 200
    assert got.json()["email"] == "prof@example.com"

    patched = client.patch(
        "/api/me/profile",
        headers=headers,
        json={"display_name": "Prof", "threshold": 6, "reading_speed_wpm": 250},
    )
    assert patched.status_code == 200
    body = patched.json()
    assert body["display_name"] == "Prof"
    assert body["threshold"] == 6
    assert body["reading_speed_wpm"] == 250


def test_profile_threshold_out_of_range_rejected(client) -> None:
    token = register(client, "prof2@example.com")["access_token"]
    response = client.patch("/api/me/profile", headers=auth_headers(token), json={"threshold": 99})
    assert response.status_code == 422


def test_admin_endpoints_forbidden_for_learner(client) -> None:
    token = register(client, "learner@example.com")["access_token"]
    headers = auth_headers(token)
    assert client.get("/api/admin/users", headers=headers).status_code == 403
    assert client.get("/api/admin/jobs", headers=headers).status_code == 403


def test_admin_lists_users_and_jobs(client, db) -> None:
    token = register(client, "boss@example.com")["access_token"]
    user = db.scalar(select(User).where(User.email == "boss@example.com"))
    assert user is not None
    user.role = UserRole.admin
    db.add(user)
    db.commit()

    headers = auth_headers(token)
    users = client.get("/api/admin/users", headers=headers)
    assert users.status_code == 200
    assert users.json()["total"] >= 1
    assert any(u["email"] == "boss@example.com" for u in users.json()["items"])

    jobs = client.get("/api/admin/jobs", headers=headers)
    assert jobs.status_code == 200
    assert "items" in jobs.json()
