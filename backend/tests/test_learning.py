from __future__ import annotations

from tests.conftest import auth_headers, register
from tests.helpers import make_pdf, pdf_upload

from app.services.ingest import run_ingest


def _ready_document(client, token: str) -> tuple[str, list[dict]]:
    body = client.post(
        "/api/documents",
        headers=auth_headers(token),
        files=pdf_upload(make_pdf(pages=2)),
        data={"title": "Reading"},
    ).json()
    run_ingest(body["job_id"])
    paragraphs = client.get(
        f"/api/documents/{body['document_id']}/paragraphs", headers=auth_headers(token)
    ).json()
    return body["document_id"], paragraphs["items"]


def _open_session(client, token: str, document_id: str) -> str:
    response = client.post(
        "/api/sessions",
        headers=auth_headers(token),
        json={"document_id": document_id, "adaptive_enabled": True},
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_sessions_expose_document_title(client) -> None:
    """Dashboard/Profile need to show which document a session belongs to."""
    token = register(client, "sesstitle@example.com")["access_token"]
    document_id, _ = _ready_document(client, token)
    session_id = _open_session(client, token, document_id)

    created = client.post(
        "/api/sessions",
        headers=auth_headers(token),
        json={"document_id": document_id, "adaptive_enabled": False},
    ).json()
    assert created["document_title"] == "Reading"

    listed = client.get("/api/sessions", headers=auth_headers(token)).json()
    by_id = {row["id"]: row for row in listed}
    assert by_id[session_id]["document_title"] == "Reading"
    assert by_id[session_id]["document_id"] == document_id

    single = client.get(f"/api/sessions/{session_id}", headers=auth_headers(token)).json()
    assert single["document_title"] == "Reading"


def test_session_detail_lists_what_happened(client) -> None:
    """History view: session metadata + paragraphs read + quizzes + terms."""
    token = register(client, "sessdetail@example.com")["access_token"]
    document_id, paragraphs = _ready_document(client, token)
    session_id = _open_session(client, token, document_id)
    prose = next((p for p in paragraphs if p["is_prose"]), paragraphs[0])

    response = client.post(
        f"/api/sessions/{session_id}/events",
        headers=auth_headers(token),
        json={
            "events": [
                {
                    "type": "visibility",
                    "paragraph_id": prose["id"],
                    "value": {"visible": True, "ratio": 0.8},
                }
            ]
        },
    )
    assert response.status_code == 200, response.text

    detail = client.get(f"/api/sessions/{session_id}/detail", headers=auth_headers(token)).json()
    assert detail["document_title"] == "Reading"
    assert detail["session_no"] == 1
    assert detail["paragraphs_read"] == 1
    assert [p["id"] for p in detail["paragraphs"]] == [prose["id"]]
    assert detail["paragraphs"][0]["ordinal"] == prose["ordinal"]
    assert detail["quizzes"] == []
    assert detail["terms"] == []


def test_session_detail_hidden_from_other_user(client) -> None:
    token_a = register(client, "detaila@example.com")["access_token"]
    token_b = register(client, "detailb@example.com")["access_token"]
    document_id, _ = _ready_document(client, token_a)
    session_id = _open_session(client, token_a, document_id)
    response = client.get(f"/api/sessions/{session_id}/detail", headers=auth_headers(token_b))
    assert response.status_code == 404


def test_sessions_get_increasing_numbers(client) -> None:
    """FIX-22: session_no increments and is unique per (user, document)."""
    token = register(client, "sessno@example.com")["access_token"]
    document_id, _ = _ready_document(client, token)
    first = _open_session(client, token, document_id)
    second = _open_session(client, token, document_id)
    numbers = {
        client.get(f"/api/sessions/{first}", headers=auth_headers(token)).json()["session_no"],
        client.get(f"/api/sessions/{second}", headers=auth_headers(token)).json()["session_no"],
    }
    assert numbers == {1, 2}


def test_dashboard_counts_only_visible_reads_and_terms(client) -> None:
    """paragraphs_read needs ratio>=0.5; term lookups via the lazy endpoint count (FIX-13)."""
    token = register(client, "dash2@example.com")["access_token"]
    document_id, paragraphs = _ready_document(client, token)
    session_id = _open_session(client, token, document_id)
    pid = paragraphs[0]["id"]

    client.post(
        f"/api/sessions/{session_id}/events",
        headers=auth_headers(token),
        json={
            "events": [
                {
                    "type": "visibility",
                    "paragraph_id": pid,
                    "value": {"visible": True, "ratio": 0.1},
                },
            ]
        },
    )
    dash = client.get(f"/api/sessions/{session_id}/dashboard", headers=auth_headers(token)).json()
    assert dash["paragraphs_read"] == 0

    client.post(
        f"/api/sessions/{session_id}/events",
        headers=auth_headers(token),
        json={
            "events": [
                {
                    "type": "visibility",
                    "paragraph_id": pid,
                    "value": {"visible": True, "ratio": 0.8},
                },
            ]
        },
    )
    dash = client.get(f"/api/sessions/{session_id}/dashboard", headers=auth_headers(token)).json()
    assert dash["paragraphs_read"] == 1

    prose = next((p for p in paragraphs if p["is_prose"]), None)
    if prose is not None:
        client.post(
            f"/api/paragraphs/{prose['id']}/contents?session_id={session_id}&content_type=term",
            headers=auth_headers(token),
        )
        dash = client.get(
            f"/api/sessions/{session_id}/dashboard", headers=auth_headers(token)
        ).json()
        assert dash["terms_looked_up"] >= 1


def test_dashboard_empty_state(client) -> None:
    token = register(client, "dash@example.com")["access_token"]
    document_id, _ = _ready_document(client, token)
    session_id = _open_session(client, token, document_id)
    dash = client.get(f"/api/sessions/{session_id}/dashboard", headers=auth_headers(token)).json()
    assert dash["empty"] is True
    assert dash["paragraphs_read"] == 0
    assert dash["quiz_accuracy"] is None
    assert dash["total_paragraphs"] >= 1


def test_events_atomic_rejects_whole_batch(client) -> None:
    token = register(client, "events@example.com")["access_token"]
    document_id, paragraphs = _ready_document(client, token)
    session_id = _open_session(client, token, document_id)
    pid = paragraphs[0]["id"]

    good = {
        "type": "dwell",
        "paragraph_id": pid,
        "value": {"dwell_ms": 9000, "baseline_ms": 4000, "ratio": 2.25},
    }
    bad = {
        "type": "visibility",
        "paragraph_id": pid,
        "value": {"visible": True, "ratio": 5.0},  # ratio out of range -> 422
    }
    response = client.post(
        f"/api/sessions/{session_id}/events",
        headers=auth_headers(token),
        json={"events": [good, bad]},
    )
    assert response.status_code == 422

    # nothing was written
    dash = client.get(f"/api/sessions/{session_id}/dashboard", headers=auth_headers(token)).json()
    assert dash["paragraphs_read"] == 0


def test_events_accept_and_update_dashboard(client) -> None:
    token = register(client, "events2@example.com")["access_token"]
    document_id, paragraphs = _ready_document(client, token)
    session_id = _open_session(client, token, document_id)
    pid = paragraphs[0]["id"]

    events = [
        {"type": "visibility", "paragraph_id": pid, "value": {"visible": True, "ratio": 0.9}},
        {
            "type": "dwell",
            "paragraph_id": pid,
            "value": {"dwell_ms": 9000, "baseline_ms": 4000, "ratio": 2.25},
        },
    ]
    response = client.post(
        f"/api/sessions/{session_id}/events", headers=auth_headers(token), json={"events": events}
    )
    assert response.status_code == 200
    assert response.json()["accepted"] == 2

    dash = client.get(f"/api/sessions/{session_id}/dashboard", headers=auth_headers(token)).json()
    assert dash["paragraphs_read"] == 1
    assert dash["empty"] is False


def test_events_reject_foreign_paragraph(client) -> None:
    token = register(client, "e3@example.com")["access_token"]
    document_id, paragraphs = _ready_document(client, token)
    session_id = _open_session(client, token, document_id)
    response = client.post(
        f"/api/sessions/{session_id}/events",
        headers=auth_headers(token),
        json={
            "events": [
                {
                    "type": "visibility",
                    "paragraph_id": "00000000-0000-0000-0000-000000000000",
                    "value": {"visible": True, "ratio": 0.5},
                }
            ]
        },
    )
    assert response.status_code == 422


def test_events_accept_null_paragraph_for_global_events(client) -> None:
    """focus/scroll/tab events legitimately carry paragraph_id=null (FIX-01)."""
    token = register(client, "globalevents@example.com")["access_token"]
    document_id, paragraphs = _ready_document(client, token)
    session_id = _open_session(client, token, document_id)
    pid = paragraphs[0]["id"]

    events = [
        {"type": "focus", "paragraph_id": None, "value": {}},
        {"type": "tab_hidden", "paragraph_id": None, "value": {}},
        {
            "type": "scroll",
            "paragraph_id": None,
            "value": {"scroll_pct": 0.4, "viewport_pct": 0.2},
        },
        {
            "type": "dwell",
            "paragraph_id": pid,
            "value": {"dwell_ms": 9000, "baseline_ms": 4000, "ratio": 2.25},
        },
    ]
    response = client.post(
        f"/api/sessions/{session_id}/events", headers=auth_headers(token), json={"events": events}
    )
    assert response.status_code == 200, response.text
    assert response.json()["accepted"] == 4


def test_events_reject_paragraph_scoped_event_without_id(client) -> None:
    """dwell needs a paragraph; a missing id must reject the whole batch (atomic)."""
    token = register(client, "needpara@example.com")["access_token"]
    document_id, _ = _ready_document(client, token)
    session_id = _open_session(client, token, document_id)

    response = client.post(
        f"/api/sessions/{session_id}/events",
        headers=auth_headers(token),
        json={
            "events": [
                {
                    "type": "dwell",
                    "paragraph_id": None,
                    "value": {"dwell_ms": 9000, "baseline_ms": 4000, "ratio": 2.25},
                }
            ]
        },
    )
    assert response.status_code == 422


def test_quiz_cannot_be_answered_twice(client) -> None:
    token = register(client, "twice@example.com")["access_token"]
    document_id, paragraphs = _ready_document(client, token)
    session_id = _open_session(client, token, document_id)
    pid = next((p for p in paragraphs if p["is_prose"]), paragraphs[0])["id"]

    quiz = client.post(
        "/api/quizzes",
        headers=auth_headers(token),
        json={"session_id": session_id, "paragraph_id": pid, "round_no": 1},
    ).json()
    first = client.post(
        f"/api/quizzes/{quiz['id']}/answer",
        headers=auth_headers(token),
        json={"answer": "wrong"},
    )
    assert first.status_code == 200
    second = client.post(
        f"/api/quizzes/{quiz['id']}/answer",
        headers=auth_headers(token),
        json={"answer": first.json()["correct_answer"]},
    )
    assert second.status_code == 422


def test_duplicate_quiz_round_conflicts(client) -> None:
    token = register(client, "dupquiz@example.com")["access_token"]
    document_id, paragraphs = _ready_document(client, token)
    session_id = _open_session(client, token, document_id)
    pid = next((p for p in paragraphs if p["is_prose"]), paragraphs[0])["id"]

    payload = {"session_id": session_id, "paragraph_id": pid, "round_no": 1}
    first = client.post("/api/quizzes", headers=auth_headers(token), json=payload)
    assert first.status_code == 201
    second = client.post("/api/quizzes", headers=auth_headers(token), json=payload)
    assert second.status_code == 409


def test_quiz_two_round_logic(client) -> None:
    token = register(client, "quiz@example.com")["access_token"]
    document_id, paragraphs = _ready_document(client, token)
    session_id = _open_session(client, token, document_id)
    prose = next((p for p in paragraphs if p["is_prose"]), paragraphs[0])
    pid = prose["id"]

    created = client.post(
        "/api/quizzes",
        headers=auth_headers(token),
        json={"session_id": session_id, "paragraph_id": pid, "round_no": 1},
    )
    assert created.status_code == 201, created.text
    quiz = created.json()
    assert quiz["round_no"] == 1

    # answer wrong -> next_round = 2
    wrong = client.post(
        f"/api/quizzes/{quiz['id']}/answer",
        headers=auth_headers(token),
        json={"answer": "definitely-wrong-answer"},
    ).json()
    assert wrong["is_correct"] is False
    assert wrong["next_round"] == 2
    assert wrong["source_sentence"]

    # round 2 changes question format
    round2 = client.post(
        "/api/quizzes",
        headers=auth_headers(token),
        json={"session_id": session_id, "paragraph_id": pid, "round_no": 2},
    )
    assert round2.status_code == 201

    # re-requesting round 1 is a conflict now (api.md: 409)
    again = client.post(
        "/api/quizzes",
        headers=auth_headers(token),
        json={"session_id": session_id, "paragraph_id": pid, "round_no": 1},
    )
    assert again.status_code == 409


def test_dashboard_counts_prose_paragraphs_only(client, db) -> None:
    """Running the app: "7/54 đoạn đã đọc" counted headings and author lines, while
    the document had 29 prose paragraphs. Both numbers now cover prose only."""
    from app.models import Paragraph

    token = register(client, "dashprose@example.com")["access_token"]
    document_id, paragraphs = _ready_document(client, token)
    assert len(paragraphs) >= 2
    heading_id = paragraphs[0]["id"]
    db.get(Paragraph, heading_id).is_prose = False
    db.commit()
    session_id = _open_session(client, token, document_id)

    client.post(
        f"/api/sessions/{session_id}/events",
        headers=auth_headers(token),
        json={
            "events": [
                {"type": "visibility", "paragraph_id": heading_id, "value": {"ratio": 0.9}},
            ]
        },
    )
    dash = client.get(f"/api/sessions/{session_id}/dashboard", headers=auth_headers(token)).json()
    prose_total = sum(1 for p in paragraphs if p["is_prose"]) - (
        1 if paragraphs[0]["is_prose"] else 0
    )
    assert dash["paragraphs_read"] == 0
    assert dash["total_paragraphs"] == prose_total
