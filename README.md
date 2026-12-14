# Trợ lý đọc hiểu tài liệu học thuật tiếng Anh — Nhóm 15

Web app hỗ trợ sinh viên đọc hiểu tài liệu học thuật tiếng Anh: **đăng ký/đăng nhập → tải PDF của mình lên → web xử lý → hỗ trợ đọc hiểu thích ứng → quiz → dashboard**.

> **Trạng thái (2026-11-28):** toàn bộ backlog A1–D9 code-complete trên nhánh sản phẩm (xem `plan/product-web-app.md` §18). 62 test backend xanh, E2E Playwright xanh, F1 gate 0.6905. Còn **hai việc cần người thật**: gán nhãn 2 người + kappa (B8.2) và usability 3–5 người (D9).

## Tính năng đã có

- **Auth**: đăng ký/đăng nhập/refresh (rotate + reuse detection)/logout/me; argon2 + JWT; refresh cookie httpOnly.
- **Ownership**: mọi endpoint tài liệu/phiên kiểm tra `owner_id`; truy cập chéo → 404. Xoá/retry yêu cầu owner chặt (không qua `public`).
- **Upload PDF**: kiểm tra magic bytes, ≤ `MAX_UPLOAD_MB` (từ chối sớm theo `Content-Length`, stream theo chunk), từ chối scan/encrypted/quá `MAX_PAGES` **đồng bộ** (chạy threadpool, không block event loop); dedupe theo `(owner_id, sha256)`; lưu UUID trên volume.
- **Ingest job**: `queued→processing→ready`, stage/progress, reaper khi restart, retry idempotent; trích text PyMuPDF theo **word/line**, phát hiện **gutter 2 cột**, tách đoạn/câu bằng **spaCy** (fallback regex) với `page_no`/`bbox`/offset.
- **Chấm độ khó (B6)**: `intrinsic_score`/`intrinsic_level`/`confidence`/`model_used`. Đường chính DeBERTa đóng băng + 6 đặc trưng + LR (artifact `data/calibration/`); fallback `surface+lr`, rồi `heuristic`, rồi Fog. Lọc đoạn không phải văn xuôi.
- **Nội dung (D)**: Gemini chính + fallback CPU (rút trích TextRank, quiz template, term); kiểm tra trích câu nguồn (similarity); quota/ngày/user (call + đoạn); cache theo đoạn; sinh top-60 + lazy on-demand.
- **Thích ứng (C)**: event SDK (scroll/visibility/focus/tab/selection/repeat/font/zoom/dwell/abandon batch atomic, event global có `paragraph_id=null`), dwell vs baseline theo wpm (cap 4.0), **cảnh báo khi đang đọc** (mốc 1/1.5/2.5/3.5×), scoring ở **client** trên **đầy đủ tín hiệu** (dwell, re-visit, bôi đen, đổi cỡ chữ, rời tab) + ngưỡng 3–8 (**persist**), popup 1/lúc 1/đoạn, quiz 2 vòng (chấm `partial`), dashboard 4 chỉ số.
- **UI (D)**: Reader (**react-pdf** + overlay tô màu theo `bbox`), Support panel (**tóm tắt → diễn giải → thuật ngữ**, citation bấm để cuộn/tô), Quiz 2 vòng, Dashboard, Profile, overlay `?debug=1`.
- **Tài liệu demo**: mỗi tài khoản tự nhận 5 PDF trong `data/seed/` (1 dễ, 1 khó, 1 công thức, 2 bản 2 cột có hình/bảng) ngay khi đăng nhập — xem `data/seed/README.md`. Đặt `SEED_ENABLED=false` để tắt.

## Cấu trúc repo

```
backend/        FastAPI + SQLAlchemy + Alembic (PostgreSQL)
frontend/       React + TypeScript + Vite + React Router + TanStack Query
docs/           Quy ước, phân công, hợp đồng, schema
data/           raw/ (PDF nguồn) + fixtures/ + calibration/ + labels/
docker-compose.yml   db + backend + frontend (nginx)
```

## Chạy native (khuyến nghị cho máy yếu/tầm trung)

Không cần Docker, không cần Postgres cài sẵn. Ba lựa chọn DB, chọn một:

1. **Postgres nhúng (dev nhanh nhất, offline)** — `pgserver` tạo DB cục bộ, dữ liệu lưu ở
   `backend/.pgtest` (gitignored).
2. **Supabase (nhẹ RAM nhất)** — đặt `SUPABASE_DB_URL` trong `backend/.env`.
3. **Postgres thật** — đặt `DATABASE_URL` trong `backend/.env`.

### Backend

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate | Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
pip install pgserver                     # chỉ cần nếu dùng Postgres nhúng
python -m spacy download en_core_web_sm  # tách câu (thiếu vẫn chạy: fallback regex)

# (a) Postgres nhúng: tự migrate + chạy uvicorn
python scripts/dev_serve.py              # http://127.0.0.1:8000

# (b) Supabase / (c) Postgres thật: đặt URL trong backend/.env rồi
alembic upgrade head
uvicorn app.main:app --reload --port 8000 --proxy-headers --forwarded-allow-ips=127.0.0.1
```

> `scripts/dev_serve.py` tự dùng `SUPABASE_DB_URL`/`DATABASE_URL` nếu đã đặt trong `.env`;
> chỉ khởi động Postgres nhúng khi không có URL nào.

### Frontend (terminal khác)

```bash
cd frontend
npm install
npm run dev        # http://localhost:5173 (proxy /api -> :8000)
```

Kiểm tra backend đang dùng DB nào: `curl -s http://localhost:8000/api/health`
(`db_backend`: `supabase` | `postgres`, `db_reachable`: true/false).

## Chạy bằng Docker Compose (tuỳ chọn — máy mạnh)

Chỉ nên dùng khi cần dựng full-stack (db + backend + frontend qua nginx) trên máy nhiều RAM,
hoặc để deploy. Docker Desktop/WSL2 chiếm thêm ~1.5–2 GB RAM.

```bash
cp .env.example .env          # đặt JWT_SECRET, GEMINI_API_KEY (tuỳ chọn)
docker compose up --build     # yêu cầu Docker daemon đang chạy
```

- Web: http://localhost:8080
- API: http://localhost:8000/docs
- DB: PostgreSQL 16 (volume `pgdata`), PDF lưu volume `uploads`.
- Docker daemon chưa bật? Khởi động Docker Desktop rồi thử lại (`docker info` phải trả về ServerVersion).

## Kiểm thử & lint

```bash
# Backend (cần PostgreSQL; pytest dùng TEST_DATABASE_URL, mặc định port 5433/ra_test)
# Không có PostgreSQL/Docker sẵn? dùng embedded Postgres (cài `pip install pgserver` vào venv):
cd backend
python tests/_run_tests.py      # hoặc: TEST_DATABASE_URL=... pytest
ruff check . && black --check .

# Migration phải chạy trên PostgreSQL
alembic upgrade head && alembic downgrade -1 && alembic upgrade head

# Frontend
cd frontend
npm run lint && npm test && npm run build

# E2E (Playwright tự khởi động Vite dev server; cần backend ở :8000)
npx playwright test

# Smoke API end-to-end (cần backend đang chạy; dùng PDF thật, không cần browser)
cd backend && python scripts/smoke_e2e.py
```

## Đánh giá độ khó (B8)

```bash
cd backend
# Eval chính thức (nhãn LLM-consensus): macro-F1 ~0.6905, gate 0.65
python scripts/eval_f1.py --labels ../data/labels/labels_consensus_text.csv --split test
# Tái tạo text cho file nhãn chỉ có paragraph_id:
python scripts/enrich_consensus_text.py
python scripts/build_calibration.py --check                             # kiểm artifact
```

## Tài liệu

- **`docs/DEPLOY.md`** — hướng dẫn deploy (Docker Compose / systemd+nginx, HTTPS, backup, sự cố)
- `plan/product-web-app.md` — kế hoạch hiện hành + §17 trạng thái triển khai
- `plan/difficulty-subsystem.md` — sub-plan chấm độ khó
- `docs/DECISIONS.md`, `docs/DATA_CONTRACT.md`, `docs/CONTRACTS/` — quyết định, schema, hợp đồng
- `docs/ASSIGNMENT.md` — phân công A–D + đặc tả UI

## Dùng Supabase thay cho Docker Postgres (tuỳ chọn)

Backend tự chọn nguồn DB theo biến `SUPABASE_DB_URL`:
- **Để trống** → dùng `DATABASE_URL` (Postgres của `docker-compose`) như bình thường.
- **Có giá trị** → ghi đè sang Supabase (tự chuẩn hoá URL + bật SSL).

```bash
# .env (gốc repo)
SUPABASE_DB_URL=postgresql://postgres.<ref>:<password>@aws-0-<region>.pooler.supabase.com:6543/postgres?pgbouncer=true
```

Áp schema và chạy:
```bash
cd backend && alembic upgrade head
# hoặc: docker compose up -d backend frontend --build
curl -s http://localhost:8000/api/health   # db_backend: supabase | docker
```

Chi tiết (lấy URI, pooler, sự cố): `docs/DEPLOY.md` mục 9.

Nếu **không** đặt Supabase URI, app dùng Docker Postgres và tự kiểm tra lúc khởi động
(log cảnh báo nếu Docker tắt, nhưng vẫn chạy). Kiểm tra: `docker compose ps`,
hoặc xem `db_reachable` trong `/api/health`.
