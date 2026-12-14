"""Demo documents: auto-provisioned on login/library open, without ingestion."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from tests.conftest import auth_headers, register

from app.config import settings
from app.services import seed

BUNDLE = {
    "version": 1,
    "docs": [
        {
            "key": "test-1",
            "title": "Test 1 — Easy",
            "source": "https://example.org/easy",
            "license": "CC0",
            "file": "test-1.pdf",
            "num_pages": 2,
            "is_single_column": True,
            "paragraphs": [
                {
                    "ordinal": 0,
                    "text": "Reading comprehension depends on many interacting factors.",
                    "page_no": 1,
                    "bbox": {
                        "x0": 10.0,
                        "y0": 20.0,
                        "x1": 300.0,
                        "y1": 40.0,
                        "page_no": 1,
                        "page_width": 612.0,
                        "page_height": 792.0,
                    },
                    "char_start": 0,
                    "char_end": 50,
                    "is_prose": True,
                    "intrinsic_score": 0.12,
                    "intrinsic_level": "easy",
                    "intrinsic_confidence": "high",
                    "model_used": "deberta+lr",
                    "sentences": [
                        {
                            "text": "Reading comprehension depends on many interacting factors.",
                            "char_start": 0,
                            "char_end": 50,
                        }
                    ],
                }
            ],
        },
        {
            "key": "test-2",
            "title": "Test 2 — Hard",
            "source": "https://example.org/hard",
            "license": "CC BY 4.0",
            "file": "test-2.pdf",
            "num_pages": 3,
            "is_single_column": False,
            "paragraphs": [],
        },
    ],
}


@pytest.fixture
def seed_bundle(tmp_path, monkeypatch):
    seed_dir = tmp_path / "seed"
    seed_dir.mkdir()
    (seed_dir / "test-1.pdf").write_bytes(b"%PDF-1.4 seed one")
    (seed_dir / "test-2.pdf").write_bytes(b"%PDF-1.4 seed two")
    (seed_dir / "bundle.json").write_text(json.dumps(BUNDLE), encoding="utf-8")
    monkeypatch.setattr(settings, "seed_dir", seed_dir)
    monkeypatch.setattr(settings, "seed_enabled", True)
    monkeypatch.setattr(seed, "_bundle", None)
    return Path(seed_dir)


def test_login_provisions_every_demo_document(client, seed_bundle) -> None:
    body = register(client, "seed@example.com")
    token = body["access_token"]

    docs = client.get("/api/documents", headers=auth_headers(token)).json()
    titles = [item["title"] for item in docs["items"]]
    assert titles == ["Test 2 — Hard", "Test 1 — Easy"] or set(titles) == {
        "Test 1 — Easy",
        "Test 2 — Hard",
    }
    assert docs["total"] == 2

    first = next(item for item in docs["items"] if item["title"].startswith("Test 1"))
    assert first["status"] == "ready"
    status = client.get(f"/api/documents/{first['id']}/status", headers=auth_headers(token)).json()
    assert status["status"] == "ready" and status["progress"] == 100

    paragraphs = client.get(
        f"/api/documents/{first['id']}/paragraphs", headers=auth_headers(token)
    ).json()
    assert paragraphs["total"] == 1
    assert paragraphs["items"][0]["intrinsic_level"] == "easy"


def test_seeding_is_idempotent(client, seed_bundle) -> None:
    token = register(client, "seed2@example.com")["access_token"]
    client.get("/api/documents", headers=auth_headers(token))
    client.get("/api/documents", headers=auth_headers(token))
    # A fresh login must not duplicate the demo corpus.
    login = client.post(
        "/api/auth/login", json={"email": "seed2@example.com", "password": "password123"}
    )
    assert login.status_code == 200
    docs = client.get("/api/documents", headers=auth_headers(token)).json()
    assert docs["total"] == 2


def test_seed_documents_are_per_user(client, seed_bundle) -> None:
    token_a = register(client, "seeda@example.com")["access_token"]
    token_b = register(client, "seedb@example.com")["access_token"]
    docs_a = client.get("/api/documents", headers=auth_headers(token_a)).json()
    docs_b = client.get("/api/documents", headers=auth_headers(token_b)).json()
    assert docs_a["total"] == docs_b["total"] == 2
    assert {d["id"] for d in docs_a["items"]}.isdisjoint({d["id"] for d in docs_b["items"]})


def test_deleting_a_demo_document_keeps_the_shared_pdf(client, seed_bundle) -> None:
    token = register(client, "seeddel@example.com")["access_token"]
    docs = client.get("/api/documents", headers=auth_headers(token)).json()
    target = docs["items"][0]
    response = client.delete(f"/api/documents/{target['id']}", headers=auth_headers(token))
    assert response.status_code == 204
    assert (seed_bundle / "test-1.pdf").exists()
    assert (seed_bundle / "test-2.pdf").exists()


def test_missing_bundle_is_not_fatal(client, tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(settings, "seed_dir", tmp_path / "absent")
    monkeypatch.setattr(settings, "seed_enabled", True)
    monkeypatch.setattr(seed, "_bundle", None)
    token = register(client, "seednone@example.com")["access_token"]
    docs = client.get("/api/documents", headers=auth_headers(token)).json()
    assert docs["total"] == 0
