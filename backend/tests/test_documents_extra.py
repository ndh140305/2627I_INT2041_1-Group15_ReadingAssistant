"""API tests for document download/status/paragraphs and retry guards."""

from __future__ import annotations

import uuid

from tests.conftest import auth_headers, register
from tests.helpers import make_pdf

from app.models import Document, DocumentStatus


def _make_document(db, owner_id, path) -> Document:
    document = Document(
        id=uuid.uuid4(),
        owner_id=owner_id,
        title="Direct doc",
        original_filename="doc.pdf",
        sha256=uuid.uuid4().hex,
        size_bytes=len(make_pdf()),
        storage_path=str(path),
        file_path=str(path),
        num_pages=1,
        status=DocumentStatus.ready,
    )
    db.add(document)
    db.commit()
    return document


def _user_id(client, email: str) -> str:
    body = register(client, email)
    return body["user"]["id"], body["access_token"]


def test_download_pdf_returns_file(client, db, tmp_path) -> None:
    uid, token = _user_id(client, "dl@example.com")
    path = tmp_path / "doc.pdf"
    path.write_bytes(make_pdf())
    document = _make_document(db, uuid.UUID(uid), path)

    response = client.get(f"/api/documents/{document.id}/file", headers=auth_headers(token))
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF-")


def test_download_missing_file_returns_404(client, db, tmp_path) -> None:
    uid, token = _user_id(client, "dl2@example.com")
    missing = tmp_path / "gone.pdf"
    document = _make_document(db, uuid.UUID(uid), missing)

    response = client.get(f"/api/documents/{document.id}/file", headers=auth_headers(token))
    assert response.status_code == 404


def test_download_non_owner_404(client, db, tmp_path) -> None:
    uid, _owner_token = _user_id(client, "owner@example.com")
    _other_id, other_token = _user_id(client, "intruder@example.com")
    path = tmp_path / "private.pdf"
    path.write_bytes(make_pdf())
    document = _make_document(db, uuid.UUID(uid), path)

    response = client.get(f"/api/documents/{document.id}/file", headers=auth_headers(other_token))
    assert response.status_code == 404


def test_status_without_job_reports_document_status(client, db, tmp_path) -> None:
    uid, token = _user_id(client, "st@example.com")
    path = tmp_path / "doc.pdf"
    path.write_bytes(make_pdf())
    document = _make_document(db, uuid.UUID(uid), path)

    response = client.get(f"/api/documents/{document.id}/status", headers=auth_headers(token))
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ready"
    assert body["job_id"] is None
    assert body["progress"] == 100


def test_paragraphs_empty_for_new_document(client, db, tmp_path) -> None:
    uid, token = _user_id(client, "para@example.com")
    path = tmp_path / "doc.pdf"
    path.write_bytes(make_pdf())
    document = _make_document(db, uuid.UUID(uid), path)

    response = client.get(f"/api/documents/{document.id}/paragraphs", headers=auth_headers(token))
    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0}


def test_retry_without_job_404(client, db, tmp_path) -> None:
    uid, token = _user_id(client, "retry@example.com")
    path = tmp_path / "doc.pdf"
    path.write_bytes(make_pdf())
    document = _make_document(db, uuid.UUID(uid), path)

    response = client.post(f"/api/documents/{document.id}/retry", headers=auth_headers(token))
    assert response.status_code == 404
