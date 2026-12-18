# Trợ lý đọc hiểu tài liệu học thuật tiếng Anh — Nhóm 15

Web app hỗ trợ sinh viên đọc tài liệu học thuật tiếng Anh:

**đăng ký/đăng nhập → tải PDF (hoặc dùng 5 tài liệu demo có sẵn) → hệ thống chấm độ khó từng đoạn → đọc với tô màu độ khó + popup hỗ trợ thích ứng → tóm tắt/diễn giải/thuật ngữ có trích dẫn → quiz 2 vòng → dashboard & lịch sử phiên.**

Stack: FastAPI + SQLAlchemy + Alembic (PostgreSQL) · React + TypeScript + Vite + react-pdf · PyMuPDF + spaCy + DeBERTa-v3-xsmall (đóng băng) + Logistic Regression.

---

## Tính năng chính

| Nhóm | Nội dung |
|---|---|
| **Auth** | Đăng ký/đăng nhập/refresh (rotate + reuse detection)/logout; Argon2 + JWT; refresh token trong cookie httpOnly |
| **Tài liệu** | Upload PDF (stream, magic bytes, giới hạn dung lượng/trang), từ chối PDF scan/mã hoá, dedupe theo `(owner_id, sha256)`; ownership chặt (truy cập chéo → 404) |
| **Ingest** | Job nền `queued → processing → ready`; trích text theo word/line, **phát hiện 2 cột theo tâm từ (mức tài liệu)**, lọc header/footer/số trang, tách câu spaCy (fallback regex), lưu `page_no`/`bbox`/char offset |
| **Chấm độ khó** | `intrinsic_score`, `intrinsic_level`, `intrinsic_confidence`, `model_used`; lọc `is_prose`; ưu tiên `deberta+lr`, fallback `heuristic` |
| **Nội dung** | Tóm tắt → diễn giải → thuật ngữ; Gemini chính + fallback CPU (trích xuất/template); kiểm tra trích dẫn khớp câu nguồn; quota/ngày/user; cache theo đoạn; sinh lazy on-demand |
| **Thích ứng** | Event SDK (visibility, dwell, selection, repeat_read, focus/blur, tab, font, zoom, scroll) gửi batch atomic; **scoring popup ở client** trên tín hiệu hành vi + prior độ khó; ngưỡng 3–8 lưu trong profile; nút **Adaptive** bật/tắt gắn với phiên đọc; popup 1/lúc, 1/đoạn |
| **Học tập** | Quiz 2 vòng (4 dạng: điền khuyết/đúng-sai/nối cặp/trắc nghiệm 4 đáp án; chấm `partial_score`, mỗi câu trả lời 1 lần); Dashboard 4 chỉ số; trang chi tiết phiên `/sessions/:id` |
| **UI** | Reader (react-pdf + overlay `bbox` tô màu theo level), sidebar đoạn, Support panel có citation bấm để cuộn/tô, Thư viện, Hồ sơ + Lịch sử phiên bấm xem chi tiết, debug `?debug=1` (overlay + console log) |

### 5 tài liệu demo

Mọi tài khoản nhận ngay 5 PDF trong `data/seed/` khi đăng nhập (hoặc mở Thư viện), không cần upload hay chờ ingest:

| Tài liệu | Nội dung | Layout | Độ khó |
|---|---|---|---|
| Test 1 | Solar System — Simple English Wikipedia | 1 cột, ảnh | dễ |
| Test 2 | Photosynthesis — Wikipedia | 1 cột, sơ đồ | khó |
| Test 3 | Attention Is All You Need (NeurIPS 2017) | 1 cột, công thức | hỗn hợp |
| Test 4 | Deep Residual Learning (CVPR 2016) | **2 cột**, hình/bảng | hỗn hợp, nghiêng khó |
| Test 5 | BERT (NAACL 2019) | **2 cột**, bảng | hỗn hợp |

Cả 5 đều nằm ngoài corpus huấn luyện (arXiv 2611.*, PLOS ONE, OneStopEnglish). Nguồn, giấy phép và cách dựng lại `bundle.json`: `data/seed/README.md`. Tắt bằng `SEED_ENABLED=false`.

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
   ├── data/seed            (5 PDF demo + bundle.json, mount read-only)
   └── data/calibration     (model.joblib + difficulty_v1.json, mount read-only)
```

- **Scoring thích ứng chạy ở client** (`frontend/src/lib/scoring.ts`): cần tín hiệu viewport/dwell của trình duyệt; server lưu event thô + `users.threshold` (D-33).
- **Chấm độ khó chạy một lần lúc ingest**; lúc đọc không tính lại, chỉ dùng `intrinsic_score` làm prior cho popup.

### Cấu trúc repo

```
backend/
  app/            FastAPI: api/, services/, schemas/, models.py, config.py, db.py
  alembic/        migrations 0001 → 0004
  scripts/        dev_serve.py, build_seed_bundle.py, eval_f1.py, eval_artifact.py, smoke_e2e.py, …
  tests/          pytest (261 test, gồm 24 file test) + _run_tests.py (embedded Postgres)
frontend/
  src/            pages/, components/, api/, lib/ (events.ts, scoring.ts + test)
  e2e/            Playwright
data/
  seed/           5 PDF demo + bundle.json + README
  calibration/    model.joblib (20 KB) + difficulty_v1.json
  labels/         nhãn người (labels_human.csv, labels_TV2.csv, labels_TV3.csv), VOA draft, eval paragraphs
  voa/            corpus VOA Learning English
  raw/            PDF nguồn để nghiên cứu (không commit)
docs/             DECISIONS, DATA_CONTRACT, CONTRACTS/, ASSIGNMENT, HANDOFF, DEMO_SCRIPT, PLAN_SESSION_IMPROVEMENTS, LOCAL_DEPLOY, schema.*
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

Compose mount sẵn `data/calibration` và `data/seed` vào `/data/...` (read-only) để model + 5 tài liệu demo có trong container; backend có healthcheck (`/api/health`), frontend chờ backend healthy. Image backend cài torch bản **CPU** từ index `download.pytorch.org/whl/cpu` để tránh kéo gói CUDA nhiều GB.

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
| Demo | `SEED_ENABLED`, `SEED_DIR` | `true`, `data/seed` (Docker: `/data/seed`) |
| Nội dung | `GEMINI_API_KEY`, `GEMINI_MODEL`, `AI_DAILY_CALL_LIMIT`, `AI_DAILY_PARAGRAPH_LIMIT` | 25 call + 200 đoạn/ngày/user |
| Thích ứng | `THRESHOLD_DEFAULT/MIN/MAX`, `WPM_MIN/MAX`, `DWELL_*` | ngưỡng 4 (3–8) |
| Độ khó | `DIFFICULTY_CALIBRATION_DIR`, `DIFFICULTY_ENCODER`, `TORCH_THREADS` | `data/calibration` (Docker: `/data/calibration`), `microsoft/deberta-v3-xsmall` |
| Rate limit | `LOGIN_RATE_LIMIT`, `UPLOAD_RATE_LIMIT` | `5/minute`, `10/hour` |

Không có `GEMINI_API_KEY` vẫn chạy đầy đủ — nội dung sinh bằng fallback CPU (trích xuất/template, không gọi mạng).

---

## Cách hệ thống chấm độ khó và bật popup

**Lúc ingest, mỗi đoạn:**

1. `difficulty.is_prose(text)` — loại bảng/công thức/tiêu đề (≥15 từ, chữ ≥55%, số ≤22%, ký hiệu ≤10%, có ít nhất một câu ≥10 từ). Không đạt → `is_prose=false`, score/level NULL.
2. Vector `[384 embedding DeBERTa (mean-pool, đóng băng) ‖ 6 đặc trưng bề mặt]` → `StandardScaler + LogisticRegression` → `p_easy, p_medium, p_hard`.
3. `intrinsic_level = argmax` (nguồn sự thật để tô màu), `intrinsic_score = 0.5 + (p_hard − p_easy)/2`, `intrinsic_confidence` theo `max(p)` (0.50 / 0.75), `low` nếu <25 từ.
4. Thiếu artifact/torch → nhánh `heuristic` (thuần đặc trưng bề mặt), `model_used` phản ánh đúng tầng.

Chi tiết & định nghĩa: `docs/DECISIONS.md` (D-29, D-33…D-36), `plan/difficulty-subsystem.md`.

**Lúc đọc, popup thích ứng** (`frontend/src/lib/scoring.ts`, ngưỡng người dùng 3–8, mặc định 4):

```
score = mốc dwell (1.0×→1, 1.5×→2, 2.5×→3, 3.5×→4)
      + min(2, bôi đen)                  (mỗi lần +1)
      + min(1.5, 0.75 × đọc lại)         (quay lại đoạn)
      + min(1.5, 0.75 × rời tab khi đang đọc)
      + min(1, 0.5 × tăng cỡ chữ)
      + 2 × intrinsic_score
```

- `baseline = word_count / reading_speed_wpm`, dwell cap ở 4×. Điểm chỉ được chấm lại ở mốc dwell (mỗi 1 giây khi đoạn hiển thị ≥30%) hoặc khi đoạn rời khung.
- SDK báo dwell live theo mốc nên popup có thể hiện **trong lúc đang đọc**; đoạn không phải văn xuôi không được chấm.
- Trả lời "Có" hạ ngưỡng 1, "Không" nâng ngưỡng 1 (lưu qua `PATCH /api/me/profile`); nút **Adaptive: Bật/Tắt** tạo phiên mới với `adaptive_enabled` tương ứng (`?adaptive=0` để mở ở chế độ Thường; `?debug=1` bật overlay tín hiệu + log console `[adaptive]`).
- Event gửi `POST /api/sessions/{id}/events` theo batch atomic (5s hoặc 200 event); lỗi thì giữ ở offline queue.

---

## API (tóm tắt)

| Nhóm | Endpoint |
|---|---|
| Auth | `POST /api/auth/register`, `/login`, `/refresh`, `/logout`; `GET /api/auth/me` |
| Tài liệu | `POST /api/documents`, `GET /api/documents`, `GET/DELETE /api/documents/{id}`, `GET /{id}/status`, `GET /{id}/paragraphs`, `GET /{id}/file`, `POST /{id}/retry` |
| Đoạn & nội dung | `GET /api/paragraphs/{id}`, `GET/POST /api/paragraphs/{id}/contents` (lazy, `content_type` = summary/explanation/term) |
| Phiên đọc | `POST /api/sessions`, `GET /api/sessions`, `GET /api/sessions/{id}`, `GET /api/sessions/{id}/dashboard`, `GET /api/sessions/{id}/detail` |
| Event | `POST /api/sessions/{id}/events` |
| Quiz | `GET /api/quizzes?session_id=…&paragraph_id=…`, `POST /api/quizzes`, `POST /api/quizzes/{id}/answer` (trả lời lại → 422, trùng vòng → 409) |
| Gợi ý | `POST /api/suggestions`, `POST /api/suggestions/{id}/feedback` |
| Profile | `GET/PATCH /api/me/profile` |
| Admin | `GET /api/admin/jobs`, `GET /api/admin/users` |
| Health | `GET /api/health` |

Mã lỗi chuẩn: 401/403 auth · 404 ownership · 409 xung đột · 413 quá dung lượng · 422 dữ liệu/PDF không hợp lệ.
Chi tiết trong `docs/CONTRACTS/`.

---

## Kiểm thử & lint

```bash
# Backend — 261 test
cd backend
python tests/_run_tests.py          # embedded Postgres; hoặc đặt TEST_DATABASE_URL rồi: pytest
ruff check . && black --check .

# Migration (phải chạy trên PostgreSQL)
alembic upgrade head && alembic downgrade -1 && alembic upgrade head

# Frontend — 24 unit test (scoring + auth client + inflight)
cd frontend
npm run lint && npm test && npm run build

# E2E Playwright (cần backend ở :8000; Playwright tự bật Vite dev server)
npx playwright test

# Smoke API end-to-end (cần backend đang chạy)
cd backend && python scripts/smoke_e2e.py
```

CI (`.github/workflows/ci.yml`) gồm 3 job: `backend` (lint, migration round-trip, pytest, báo cáo F1 trên `data/labels/labels_human.csv` — không chặn theo D-05), `frontend` (lint, unit test, build), `e2e` (Postgres service + backend + Vite + Playwright).

## Đánh giá độ khó

```bash
cd backend
python scripts/eval_f1.py --labels ../data/labels/labels_human.csv --split test
```

- Artifact hiện tại là **v3**: `[384 embedding ‖ 6 đặc trưng]`, train trên nhãn người `data/labels/labels_human.csv` (302 đoạn văn xuôi arXiv + VOA).
- Kết quả trên tập test (86 đoạn): **macro-F1 0.5537** (CI 95% bootstrap [0.452, 0.650]; baseline majority 0.222, Gunning-Fog 0.418); cross-validation leave-one-document-out 0.6554.
- Model v2 cũ (nhãn LLM-consensus) đạt 0.690 trên 52 đoạn — không còn dùng; `data/calibration/model.joblib` giờ là v3.
- Nhãn người mới có một người gán (TV2) + bản nháp VOA; bước 2 người gán độc lập + Cohen's kappa (B8.2) vẫn chưa hoàn tất.

## Giới hạn đã biết

- **F1 dưới ngưỡng 0.65** trên nhãn người (0.5537) — ghi nhận theo D-05, không che giấu; mảng trung bình (`medium`) yếu nhất.
- **Usability (D9) chưa có số liệu người thật** (SUS ≥ 70).
- **Nhãn người chưa đủ 2 annotator** (kappa chưa có).
- **Adaptive không lưu điểm qua phiên**: score tính lại mỗi phiên, chỉ ngưỡng và `intrinsic_score` của đoạn được giữ; với ngưỡng mặc định 4 cần dwell ≥2.5× baseline hoặc tín hiệu thêm mới bật popup.
- **Gemini** là mạng ngoài; khi không tới được, mỗi lần sinh nội dung có thể chờ retry (timeout 60s × 3) trước khi fallback CPU.

## Tài liệu

- `docs/DECISIONS.md` — quyết định thiết kế
- `docs/DATA_CONTRACT.md`, `docs/schema.md` — dữ liệu và schema
- `docs/CONTRACTS/` — hợp đồng API, event, nội dung, config
- `docs/ASSIGNMENT.md`, `plan/product-web-app.md`, `plan/difficulty-subsystem.md` — yêu cầu và kế hoạch
- `docs/HANDOFF.md` — bàn giao dự án
- `docs/DEMO_SCRIPT.md` — kịch bản demo
- `docs/PLAN_SESSION_IMPROVEMENTS.md` — kế hoạch cải tiến phiên/tiến độ
- `docs/LOCAL_DEPLOY.md` — hướng dẫn chạy/deploy chi tiết
- `data/seed/README.md` — nguồn và giấy phép 5 tài liệu demo

## Giấy phép

MIT — xem `LICENSE`.
