"""End-to-end smoke against a live backend (real HTTP, temp Postgres).

Exercises the main product flow with a real PDF: register -> upload -> ingest ->
read paragraph -> session -> events -> quiz -> answer -> dashboard. Prints a
pass/fail line per step and exits non-zero on the first failure.
"""

from __future__ import annotations

import io
import sys
import time

import fitz
import httpx

BASE = "http://127.0.0.1:8000"
EMAIL = f"smoke_{int(time.time())}@example.com"
PASSWORD = "password123"

PROSE = (
    "Reading comprehension depends on many interacting factors. The surface structure of a "
    "sentence, the familiarity of its words, and the density of its ideas all shape how much "
    "effort a reader must invest. Researchers have long debated whether simple formulas can "
    "capture this complexity. Experiments with controlled corpora suggest that human labels "
    "carry information that formulas miss. A practical system therefore combines behavioral "
    "signals with static text features to decide when to offer help. The model must also stay "
    "stable when the same paragraph is scored twice in a row. Short paragraphs are especially "
    "hard because formulas need length to stabilise their estimates."
)


def make_pdf() -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_textbox(fitz.Rect(72, 72, 540, 720), PROSE, fontsize=11)
    data = doc.tobytes()
    doc.close()
    return data


def check(name: str, condition: bool, detail: str = "") -> None:
    line = f"{'PASS' if condition else 'FAIL'}  {name}"
    if detail:
        line += f" :: {detail}"
    print(line.encode("ascii", "replace").decode())
    if not condition:
        sys.exit(1)


def main() -> int:
    client = httpx.Client(base_url=BASE, timeout=120.0)

    r = client.post("/api/auth/register", json={"email": EMAIL, "password": PASSWORD})
    check("register", r.status_code == 201, r.text[:200])
    token = r.json()["access_token"]
    h = {"Authorization": f"Bearer {token}"}

    r = client.post(
        "/api/documents",
        headers=h,
        files={"file": ("smoke.pdf", io.BytesIO(make_pdf()), "application/pdf")},
        data={"title": "Smoke"},
    )
    check("upload", r.status_code == 201, r.text[:200])
    body = r.json()
    doc_id = body["document_id"]

    status = {}
    for _ in range(60):
        status = client.get(f"/api/documents/{doc_id}/status", headers=h).json()
        if status["status"] in ("ready", "failed"):
            break
        time.sleep(1)
    check("ingest ready", status.get("status") == "ready", str(status.get("error")))

    paras = client.get(f"/api/documents/{doc_id}/paragraphs", headers=h).json()
    check("paragraphs", paras["total"] >= 1, f"total={paras['total']}")
    first = paras["items"][0]
    check(
        "has bbox/page", first["page_no"] >= 1 and first["bbox"] is not None, str(first["page_no"])
    )
    check(
        "page size in bbox",
        bool(first["bbox"] and first["bbox"].get("page_width")),
        str(first["bbox"]),
    )

    detail = client.get(f"/api/paragraphs/{first['id']}", headers=h).json()
    check("paragraph detail", "sentences" in detail and len(detail["sentences"]) >= 1)

    sess = client.post("/api/sessions", headers=h, json={"document_id": doc_id}).json()
    session_id = sess["id"]
    check("session", sess["session_no"] == 1)

    r = client.post(
        f"/api/sessions/{session_id}/events",
        headers=h,
        json={
            "events": [
                {"type": "focus", "paragraph_id": None, "value": {}},
                {"type": "tab_hidden", "paragraph_id": None, "value": {}},
                {
                    "type": "visibility",
                    "paragraph_id": first["id"],
                    "value": {"visible": True, "ratio": 0.9},
                },
                {
                    "type": "dwell",
                    "paragraph_id": first["id"],
                    "value": {"dwell_ms": 9000, "baseline_ms": 4000, "ratio": 2.25},
                },
            ]
        },
    )
    check("events (null paragraph accepted)", r.status_code == 200, r.text[:200])
    check("events accepted=4", r.json()["accepted"] == 4)

    # support content (lazy generation, fallback CPU since no Gemini key)
    r = client.post(
        f"/api/paragraphs/{first['id']}/contents?session_id={session_id}&content_type=term",
        headers=h,
    )
    check("lazy content", r.status_code == 200 and isinstance(r.json(), list), r.text[:200])

    quiz = client.post(
        "/api/quizzes",
        headers=h,
        json={"session_id": session_id, "paragraph_id": first["id"], "round_no": 1},
    )
    check("quiz create", quiz.status_code == 201, quiz.text[:200])
    q = quiz.json()
    ans = client.post(
        f"/api/quizzes/{q['id']}/answer", headers=h, json={"answer": "definitely-wrong"}
    )
    check("quiz answer", ans.status_code == 200, ans.text[:200])
    check("answer has partial", "partial" in ans.json())
    again = client.post(f"/api/quizzes/{q['id']}/answer", headers=h, json={"answer": "x"})
    check("re-answer blocked (422)", again.status_code == 422)

    dup = client.post(
        "/api/quizzes",
        headers=h,
        json={"session_id": session_id, "paragraph_id": first["id"], "round_no": 1},
    )
    check("duplicate round 409", dup.status_code == 409, str(dup.status_code))

    dash = client.get(f"/api/sessions/{session_id}/dashboard", headers=h).json()
    check("dashboard read>=1", dash["paragraphs_read"] >= 1, str(dash))
    check("dashboard terms", dash["terms_looked_up"] >= 1, str(dash))

    prof = client.patch("/api/me/profile", headers=h, json={"threshold": 3})
    check("profile threshold", prof.status_code == 200 and prof.json()["threshold"] == 3)

    print("SMOKE OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
