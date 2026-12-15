# Trợ lý đọc hiểu tài liệu học thuật tiếng Anh — Nhóm 15

Web app hỗ trợ sinh viên đọc tài liệu học thuật tiếng Anh:

**đăng ký/đăng nhập → tải PDF (hoặc dùng 5 tài liệu demo có sẵn) → hệ thống chấm độ khó từng đoạn → đọc với tô màu độ khó + popup hỗ trợ thích ứng → tóm tắt/diễn giải/thuật ngữ có trích dẫn → quiz 2 vòng → dashboard tiến độ.**

Stack: FastAPI + SQLAlchemy + Alembic (PostgreSQL) · React + TypeScript + Vite + react-pdf · PyMuPDF + spaCy + DeBERTa-v3-xsmall (đóng băng) + Logistic Regression.

---

## Tính năng chính

| Nhóm | Nội dung |
|---|---|
| **Auth** | Đăng ký/đăng nhập/refresh (rotate + reuse detection)/logout; Argon2 + JWT; refresh token trong cookie httpOnly |
| **Tài liệu** | Upload PDF (stream, magic bytes, giới hạn dung lượng/trang), từ chối PDF scan/mã hoá, dedupe theo `(owner_id, sha256)`; ownership chặt (truy cập chéo → 404) |
| **Ingest** | Job nền `queued → processing → ready`; trích text theo word/line, **phát hiện 2 cột theo tâm từ (mức tài liệu)**, tách câu spaCy (fallback regex), lưu `page_no`/`bbox`/char offset |
| **Chấm độ khó** | `intrinsic_score`, `intrinsic_level`, `intrinsic_confidence`, `model_used`; lọc `is_prose`; ưu tiên `deberta+lr`, fallback `heuristic` |
| **Nội dung** | Tóm tắt → diễn giải → thuật ngữ; Gemini chính + fallback CPU (TextRank/template); kiểm tra trích dẫn khớp câu nguồn; quota/ngày/user; cache theo đoạn; sinh lazy on-demand |
| **Thích ứng** | Event SDK (visibility, dwell, selection, repeat_read, focus/blur, tab, font, zoom, scroll) gửi batch atomic; **scoring popup ở client** (0–15) trên đủ tín hiệu + prior độ khó; ngưỡng 3–8 lưu vào profile; popup 1/lúc, 1/đoạn |
| **Học tập** | Quiz 2 vòng (chấm `partial_score`), dashboard 4 chỉ số, overlay debug `?debug=1` |
| **UI** | Reader (react-pdf + overlay `bbox` tô màu theo level), sidebar đoạn, Support panel có citation bấm để cuộn/tô, Profile, Thư viện |

### 5 tài liệu demo 

| Tài liệu | Nội dung | Layout | Độ khó |
|---|---|---|---|
| Test 1 | Solar System — Simple English Wikipedia | 1 cột, ảnh | dễ |
| Test 2 | Photosynthesis — Wikipedia | 1 cột, sơ đồ | khó |
| Test 3 | Attention Is All You Need (NeurIPS 2017) | 1 cột, công thức | hỗn hợp |
| Test 4 | Deep Residual Learning (CVPR 2016) | **2 cột**, hình/bảng | hỗn hợp, nghiêng khó |
| Test 5 | BERT (NAACL 2019) | **2 cột**, bảng | hỗn hợp |

Cả 5 đều nằm ngoài corpus huấn luyện (arXiv `2611.*`, PLOS ONE, OneStopEnglish). Chi tiết nguồn, giấy phép và cách dựng lại `bundle.json`: `data/seed/README.md`. Tắt bằng `SEED_ENABLED=false`.

---

## Kiến trúc

```
Browser (React)
   │  /api/*  (same-origin)
   ▼
frontend nginx (Docker)  /  Vite dev proxy (native)
   │
   ▼
FastAPI (backend)
   ├── PostgreSQL 16        (documents, paragraphs, sessions, events, quizzes, …)
   ├── data/uploads         (PDF người dùng)
   ├── data/seed            (5 PDF demo + bundle.json, đọc-only)
   └── data/calibration     (model.joblib + difficulty_v1.json)
```

- **Scoring thích ứng chạy ở client** (`frontend/src/lib/scoring.ts`): cần tín hiệu viewport/dwell của trình duyệt; server chỉ lưu event thô + `users.threshold` (quyết định D-33).
- **Chấm độ khó chạy một lần lúc ingest**; lúc đọc không tính lại, chỉ dùng `intrinsic_score` làm prior cho popup.

### Cấu trúc repo

```
backend/
  app/            FastAPI: api/, services/, schemas/, models.py, config.py, db.py
  alembic/        migrations (0001 → 0003)
  scripts/        dev_serve.py, build_seed_bundle.py, eval_artifact.py, eval_f1.py, smoke_e2e.py, …
  tests/          pytest (140 test) + _run_tests.py (embedded Postgres)
frontend/
  src/            pages/, components/, api/, lib/ (events.ts, scoring.ts + test)
  e2e/            Playwright
data/
  seed/           5 tài liệu demo + bundle.json + README
  calibration/    model.joblib (20 KB) + difficulty_v1.json
  raw/            PDF nguồn để nghiên cứu (không commit)
  candidates.json, fetch_arxiv.py, finalize_sources.py
docs/             DECISIONS, DATA_CONTRACT, CONTRACTS/, ASSIGNMENT, LOCAL_DEPLOY, schema.*
plan/             product-web-app.md, difficulty-subsystem.md
.github/workflows/ci.yml
docker-compose.yml
```

---

## Chạy local

Yêu cầu: Python 3.10+, Node 20+.

### 1. Backend

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate   |  Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
pip install pgserver                      # chỉ cần khi dùng Postgres nhúng
python -m spacy download en_core_web_sm   # thiếu vẫn chạy: fallback regex
```

Chọn **một** nguồn DB:

**(a) Postgres nhúng — nhanh nhất, không cần Docker hay Postgres cài sẵn**

```bash
python scripts/dev_serve.py --embedded
# tự khởi động PostgreSQL cục bộ (backend/.pgtest), alembic upgrade head, rồi uvicorn
# → http://127.0.0.1:8000  (docs: /docs, health: /api/health)
```

> `pgserver` chọn port ngẫu nhiên mỗi lần nên URL chỉ tồn tại trong tiến trình — không ghi vào `.env`.
> Cờ `--embedded` bỏ qua `SUPABASE_DB_URL`/`DATABASE_URL` trong `backend/.env`.

**(b) Supabase hoặc PostgreSQL thật** — đặt `SUPABASE_DB_URL` / `DATABASE_URL` trong `backend/.env`:

```bash
alembic upgrade head
uvicorn app.main:app --reload --port 8000 --proxy-headers --forwarded-allow-ips=127.0.0.1
```

> Khi có `SUPABASE_DB_URL`, nó **ghi đè** `DATABASE_URL` (tự chuẩn hoá URL, bật SSL, tắt prepared statements cho pooler).

**(c) Docker Compose** (db + backend + frontend nginx, tốn ~1.5–2 GB RAM):

```bash
cp .env.example .env      # đổi JWT_SECRET, GEMINI_API_KEY nếu có
docker compose up -d --build
# Web http://localhost:8080 · API http://localhost:8000/docs
```

Kiểm tra trạng thái: `curl -s http://127.0.0.1:8000/api/health`

```json
{"status":"ok","difficulty_backend":"deberta+lr","db_backend":"postgres","db_reachable":true}
```

- `difficulty_backend`: `deberta+lr` (đủ torch + weights + `model.joblib`) hoặc `heuristic` (fallback).
- `db_backend`: `supabase` | `postgres`.

### 2. Frontend

```bash
cd frontend
npm install
npm run dev        # http://localhost:5173 — Vite proxy /api → http://localhost:8000
```

Mở `http://localhost:5173` → đăng ký tài khoản → 5 tài liệu demo đã sẵn sàng trong Thư viện.

### Biến môi trường chính

Đầy đủ trong `.env.example` (và `backend/.env.example`). Nhóm quan trọng:

| Nhóm | Biến | Mặc định |
|---|---|---|
| DB | `DATABASE_URL`, `SUPABASE_DB_URL`, `POSTGRES_*` | `postgresql+psycopg://postgres:postgres@localhost:5432/reading_assistant` |
| Auth | `JWT_SECRET`, `ACCESS_TOKEN_MINUTES`, `REFRESH_TOKEN_DAYS`, `COOKIE_SECURE` | 15 phút / 7 ngày / false |
| Upload | `MAX_UPLOAD_MB`, `MAX_PAGES`, `MAX_PARAGRAPHS`, `JOB_TIMEOUT_MINUTES`, `STORAGE_ROOT` | 25 / 100 / 400 / 30 |
| Demo | `SEED_ENABLED`, `SEED_DIR` | `true`, `data/seed` |
| Nội dung | `GEMINI_API_KEY`, `GEMINI_MODEL`, `AI_DAILY_CALL_LIMIT`, `AI_DAILY_PARAGRAPH_LIMIT` | 25 call + 200 đoạn/ngày/user |
| Thích ứng | `THRESHOLD_DEFAULT/MIN/MAX`, `WPM_MIN/MAX`, `DWELL_*` | ngưỡng 4 (3–8) |
| Độ khó | `DIFFICULTY_CALIBRATION_DIR`, `DIFFICULTY_ENCODER`, `TORCH_THREADS` | `data/calibration`, `microsoft/deberta-v3-xsmall` |
| Rate limit | `LOGIN_RATE_LIMIT`, `UPLOAD_RATE_LIMIT` | `5/minute`, `10/hour` |

Không có `GEMINI_API_KEY` vẫn chạy đầy đủ — nội dung sinh bằng fallback CPU.

---

## Cách hệ thống chấm độ khó và bật popup

**Lúc ingest, mỗi đoạn:**

1. `difficulty.is_prose(text)` — loại bảng/công thức/tiêu đề (≥15 từ, chữ ≥55%, số ≤22%, ký hiệu ≤10%, có ít nhất một câu ≥10 từ). Không đạt → `is_prose=false`, score/level NULL.
2. Vector `[384 embedding DeBERTa (mean-pool, đóng băng) ‖ 6 đặc trưng bề mặt]` → `StandardScaler + LogisticRegression` → `p_easy, p_medium, p_hard`.
3. `intrinsic_level = argmax` (nguồn sự thật để tô màu), `intrinsic_score = 0.5 + (p_hard − p_easy)/2`, `intrinsic_confidence` theo `max(p)` (0.50 / 0.75), `low` nếu <25 từ.
4. Thiếu artifact/torch → nhánh `heuristic` (thuần đặc trưng bề mặt), `model_used` phản ánh đúng tầng.

Chi tiết & định nghĩa: `docs/DECISIONS.md` (D-29, D-33…D-36), `plan/difficulty-subsystem.md`.

**Lúc đọc, popup thích ứng** (`frontend/src/lib/scoring.ts`, thang 0–15, ngưỡng người dùng 3–8):

```
score = mốc dwell (1.0×→1, 1.5×→2, 2.5×→3, 3.5×→4)
      + min(2, rời khung nhìn) + min(1.5, 0.75×rời tab)
      + min(2, bôi đen) + min(1.5, 0.75×đọc lại) + min(1, 0.5×tăng cỡ chữ)
      + 1 nếu bỏ dở + 2 × intrinsic_score
```

- `baseline = word_count / reading_speed_wpm`, dwell cap ở 4×.
- SDK báo dwell live mỗi 1s theo mốc nên popup có thể hiện **trong lúc đang đọc**.
- Trả lời "Có" hạ ngưỡng 1, "Không" nâng ngưỡng 1 (lưu qua `PATCH /api/me/profile`).
- Event gửi `POST /api/sessions/{id}/events` theo batch atomic (5s hoặc 200 event); lỗi thì giữ ở offline queue.

---

## API (tóm tắt)

| Nhóm | Endpoint |
|---|---|
| Auth | `POST /api/auth/register`, `/login`, `/refresh`, `/logout`; `GET /api/auth/me` |
| Tài liệu | `POST /api/documents`, `GET /api/documents`, `GET/DELETE /api/documents/{id}`, `GET /{id}/status`, `GET /{id}/paragraphs`, `GET /{id}/file`, `POST /{id}/retry` |
| Đoạn & nội dung | `GET /api/paragraphs/{id}`, `GET/POST /api/paragraphs/{id}/contents` (lazy, `content_type` = summary/explanation/term) |
| Phiên đọc | `POST /api/sessions`, `GET /api/sessions`, `GET /api/sessions/{id}`, `GET /api/sessions/{id}/dashboard` |
| Event | `POST /api/sessions/{id}/events` |
| Quiz | `POST /api/quizzes`, `POST /api/quizzes/{id}/answer` (trả lời lại → 422, trùng vòng → 409) |
| Gợi ý | `POST /api/suggestions`, `POST /api/suggestions/{id}/feedback` |
| Profile | `GET/PATCH /api/me/profile` |
| Admin | `GET /api/admin/jobs`, `GET /api/admin/users` |
| Health | `GET /api/health` |

Mã lỗi chuẩn: 401/403 auth · 404 ownership · 409 xung đột · 413 quá dung lượng · 422 dữ liệu/PDF không hợp lệ.
Chi tiết trong `docs/CONTRACTS/`.

---

## Kiểm thử & lint

```bash
# Backend — 140 test
cd backend
python tests/_run_tests.py          # embedded Postgres; hoặc đặt TEST_DATABASE_URL rồi: pytest
ruff check . && black --check .

# Migration (phải chạy trên PostgreSQL)
alembic upgrade head && alembic downgrade -1 && alembic upgrade head

# Frontend — 21 unit test (scoring + auth client)
cd frontend
npm run lint && npm test && npm run build

# E2E Playwright (cần backend ở :8000; Playwright tự bật Vite dev server)
npx playwright test

# Smoke API end-to-end (cần backend đang chạy)
cd backend && python scripts/smoke_e2e.py
```

CI (`.github/workflows/ci.yml`) gồm 3 job: `backend` (lint, migration round-trip, pytest, F1 gate), `frontend` (lint, unit test, build), `e2e` (Postgres service + backend + Vite + Playwright).

## Đánh giá độ khó

```bash
cd backend
python scripts/eval_artifact.py     # macro-F1 trên tập test consensus + đo bias theo độ dài
python scripts/eval_f1.py --labels ../data/labels/labels_consensus_text.csv --split test
```

- Artifact hiện tại: **macro-F1 0.690** trên 52 đoạn test thật (nhãn LLM-consensus 2 lượt, không phải nhãn người), OneStopEnglish test 0.944.
- Các file nhãn `data/labels/` **không commit** — clone mới cần bổ sung mới chạy được `eval_f1.py` / F1 gate; `eval_artifact.py` báo rõ nếu thiếu.

## Giấy phép

MIT — xem `LICENSE`.
