from __future__ import annotations

from tests.conftest import auth_headers, register
from tests.helpers import PROSE, make_pdf, make_scan_pdf, pdf_upload

from app.services.ingest import run_ingest


def _upload(client, token: str, data: bytes, title: str = "T"):
    return client.post(
        "/api/documents",
        headers=auth_headers(token),
        files=pdf_upload(data),
        data={"title": title},
    )


def test_upload_rejects_non_pdf(client) -> None:
    token = register(client, "u1@example.com")["access_token"]
    response = client.post(
        "/api/documents",
        headers=auth_headers(token),
        files={"file": ("x.pdf", b"not a pdf", "application/pdf")},
    )
    assert response.status_code == 422


def test_upload_rejects_scan(client) -> None:
    token = register(client, "u2@example.com")["access_token"]
    response = _upload(client, token, make_scan_pdf())
    assert response.status_code == 422


def test_upload_rejects_encrypted(client) -> None:
    token = register(client, "u3@example.com")["access_token"]
    response = _upload(client, token, make_pdf(encrypted=True))
    assert response.status_code == 422


def test_upload_accepts_pdf_and_dedupes(client, db) -> None:
    token = register(client, "u4@example.com")["access_token"]
    data = make_pdf(pages=2)
    first = _upload(client, token, data)
    assert first.status_code == 201, first.text
    body = first.json()
    assert body["deduplicated"] is False

    run_ingest_body = body
    # second identical upload -> deduplicated, no new job
    second = _upload(client, token, data)
    assert second.status_code == 201
    assert second.json()["deduplicated"] is True
    assert second.json()["document_id"] == run_ingest_body["document_id"]

    docs = client.get("/api/documents", headers=auth_headers(token)).json()
    assert docs["total"] == 1


def test_upload_rejects_oversize_body(client, monkeypatch) -> None:
    """FIX-08: the declared size is rejected before the body is consumed."""
    from app.config import settings

    monkeypatch.setattr(settings, "max_upload_mb", 1)
    token = register(client, "big@example.com")["access_token"]
    response = client.post(
        "/api/documents",
        headers={**auth_headers(token), "Content-Length": str(10 * 1024 * 1024)},
        files=pdf_upload(make_pdf()),
    )
    assert response.status_code == 413


def test_upload_rate_limit_is_per_user(client, monkeypatch) -> None:
    """A7: upload limit is keyed per authenticated user, not shared by IP."""
    from app.config import settings
    from app.core.ratelimit import limiter

    limiter._hits.clear()
    monkeypatch.setattr(settings, "upload_rate_limit", "2/hour")
    token_a = register(client, "quota_a@example.com")["access_token"]
    token_b = register(client, "quota_b@example.com")["access_token"]

    assert _upload(client, token_a, make_pdf(text=PROSE)).status_code == 201
    assert _upload(client, token_a, make_pdf(text=PROSE + " trailing words")).status_code == 201
    assert _upload(client, token_a, make_pdf(text=PROSE + " more trailing")).status_code == 429

    # user B, same IP, still has its own quota
    assert _upload(client, token_b, make_pdf(text=PROSE + " distinct body")).status_code == 201
    limiter._hits.clear()


def test_ingest_pipeline_produces_paragraphs(client, db) -> None:
    token = register(client, "u5@example.com")["access_token"]
    body = _upload(client, token, make_pdf(pages=2)).json()
    run_ingest(body["job_id"])

    status = client.get(
        f"/api/documents/{body['document_id']}/status", headers=auth_headers(token)
    ).json()
    assert status["status"] == "ready"

    paragraphs = client.get(
        f"/api/documents/{body['document_id']}/paragraphs", headers=auth_headers(token)
    ).json()
    assert paragraphs["total"] >= 1
    first = paragraphs["items"][0]
    assert first["page_no"] >= 1
    assert first["is_prose"] in (True, False)


def test_ownership_404(client) -> None:
    token_a = register(client, "owner@example.com")["access_token"]
    token_b = register(client, "intruder@example.com")["access_token"]
    body = _upload(client, token_a, make_pdf()).json()

    assert (
        client.get(
            f"/api/documents/{body['document_id']}", headers=auth_headers(token_a)
        ).status_code
        == 200
    )
    assert (
        client.get(
            f"/api/documents/{body['document_id']}", headers=auth_headers(token_b)
        ).status_code
        == 404
    )
    assert (
        client.get(
            f"/api/documents/{body['document_id']}/status", headers=auth_headers(token_b)
        ).status_code
        == 404
    )


def test_non_owner_cannot_delete_public_document(client, db) -> None:
    """FIX-06: read access to a public doc must not grant delete/retry."""
    from app.models import Document, DocumentVisibility

    token_a = register(client, "pubowner@example.com")["access_token"]
    token_b = register(client, "pubother@example.com")["access_token"]
    body = _upload(client, token_a, make_pdf()).json()
    doc = db.get(Document, body["document_id"])
    doc.visibility = DocumentVisibility.public
    db.commit()

    response = client.delete(f"/api/documents/{body['document_id']}", headers=auth_headers(token_b))
    assert response.status_code == 404
    assert (
        client.get(
            f"/api/documents/{body['document_id']}", headers=auth_headers(token_a)
        ).status_code
        == 200
    )


def test_delete_document_removes_file(client, db) -> None:
    import os

    token = register(client, "deleter@example.com")["access_token"]
    body = _upload(client, token, make_pdf()).json()
    from app.models import Document

    doc = db.get(Document, body["document_id"])
    assert doc is not None
    path = doc.storage_path
    assert path and os.path.exists(path)

    response = client.delete(f"/api/documents/{body['document_id']}", headers=auth_headers(token))
    assert response.status_code == 204
    assert not os.path.exists(path)
    assert (
        client.get(f"/api/documents/{body['document_id']}", headers=auth_headers(token)).status_code
        == 404
    )
