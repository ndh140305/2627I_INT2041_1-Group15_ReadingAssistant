import uuid

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Document, DocumentVisibility, IngestJob, JobStatus, User


def register(client: TestClient, email: str, password: str = "password123") -> dict:
    response = client.post(
        "/api/auth/register",
        json={"email": email, "password": password, "display_name": "Test"},
    )
    assert response.status_code == 201
    return response.json()


def test_register_login_refresh_logout(client: TestClient) -> None:
    register(client, "one@example.com")

    duplicate = client.post(
        "/api/auth/register",
        json={"email": "one@example.com", "password": "password123"},
    )
    assert duplicate.status_code == 409

    login = client.post(
        "/api/auth/login",
        json={"email": "one@example.com", "password": "password123"},
    )
    assert login.status_code == 200
    access = login.json()["access_token"]
    assert "refresh_token" in client.cookies

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {access}"})
    assert me.status_code == 200
    assert me.json()["email"] == "one@example.com"

    refresh = client.post("/api/auth/refresh")
    assert refresh.status_code == 200
    rotated_access = refresh.json()["access_token"]
    assert rotated_access

    logout = client.post("/api/auth/logout")
    assert logout.status_code == 200
    assert "refresh_token" not in client.cookies


def test_wrong_password_and_refresh_reuse(client: TestClient) -> None:
    register(client, "reuse@example.com")
    login = client.post(
        "/api/auth/login",
        json={"email": "reuse@example.com", "password": "wrong-password"},
    )
    assert login.status_code == 401

    login = client.post(
        "/api/auth/login",
        json={"email": "reuse@example.com", "password": "password123"},
    )
    assert login.status_code == 200
    first_refresh = client.cookies.get("refresh_token")

    rotated = client.post("/api/auth/refresh")
    assert rotated.status_code == 200
    assert client.cookies.get("refresh_token") != first_refresh

    client.cookies.set("refresh_token", first_refresh)
    reused = client.post("/api/auth/refresh")
    assert reused.status_code == 401


def test_document_owner_404(client: TestClient, db_session: Session) -> None:
    owner = register(client, "owner@example.com")
    register(client, "other@example.com")
    owner_row = db_session.get(User, uuid.UUID(owner["id"]))
    assert owner_row is not None
    document = Document(
        id=uuid.uuid4(),
        owner_id=owner_row.id,
        title="Private",
        visibility=DocumentVisibility.private,
    )
    db_session.add(document)
    db_session.commit()

    other_login = client.post(
        "/api/auth/login",
        json={"email": "other@example.com", "password": "password123"},
    )
    assert other_login.status_code == 200
    access = other_login.json()["access_token"]
    forbidden = client.get(
        f"/api/documents/{document.id}",
        headers={"Authorization": f"Bearer {access}"},
    )
    assert forbidden.status_code == 404


def test_document_status_from_job(client: TestClient, db_session: Session) -> None:
    owner = register(client, "status-owner@example.com")
    owner_row = db_session.get(User, uuid.UUID(owner["id"]))
    assert owner_row is not None

    document = Document(
        owner_id=owner_row.id,
        title="Status document",
        visibility=DocumentVisibility.private,
        status="pending",
    )
    db_session.add(document)
    db_session.flush()
    job = IngestJob(
        document_id=document.id,
        user_id=owner_row.id,
        status=JobStatus.queued,
        stage="queued",
        progress=0,
        attempts=0,
    )
    db_session.add(job)
    db_session.commit()

    login = client.post(
        "/api/auth/login",
        json={"email": "status-owner@example.com", "password": "password123"},
    )
    assert login.status_code == 200
    access = login.json()["access_token"]

    response = client.get(
        f"/api/documents/{document.id}/status",
        headers={"Authorization": f"Bearer {access}"},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "queued"
    assert response.json()["stage"] == "queued"
