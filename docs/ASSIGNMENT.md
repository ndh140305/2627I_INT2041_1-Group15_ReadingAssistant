# Phân công thành viên — Nhóm 15 (hướng sản phẩm)

> Plan hiện hành: **`plan/product-web-app.md`** (web sản phẩm: đăng nhập + tự upload PDF).
> Hợp đồng: `docs/DATA_CONTRACT.md` (schema v3) + `docs/BOOTSTRAP_TASKS.md` (Bootstrap v2).
> **Mã công việc:** `<A|B|C|D><số>` — ví dụ `A1`, `B5`, `C2`, `D4`. Dùng đúng mã này khi đặt branch/PR (xem `docs/CONTRIBUTING.md`).
> Ký hiệu trạng thái: ⬜ chưa làm · ✅ hoàn thành (chỉ cập nhật khi task thực sự xong).

## Workstream

| Thành viên | Workstream | Nội dung chính |
|---|---|---|
| **TV1** | **A. Nền tảng & Auth** | Migration/DB, auth backend, ownership dependency, Docker/CI, documents API, UI Login/Register/Library/Upload |
| **TV2** | **B. Ingest & dữ liệu** | Upload validation, PyMuPDF extract, tách đoạn/câu + `page_no`/`bbox`, chấm `intrinsic_score`/`intrinsic_level`, job status, script F1 |
| **TV3** | **C. Thích ứng** | Event SDK, scoring hành vi, ngưỡng 3–8, popup, quiz 2 vòng, dashboard API |
| **TV4** | **D. Nội dung & UI học tập** | Gemini + fallback CPU, kiểm tra trích dẫn, quota/ngày, Reader/Support/Quiz/Dashboard UI, báo cáo gọn |

## A — Nền tảng & Auth (TV1)

| Mã | Việc | DoD (kiểm chứng) | Tuần | Trạng thái |
|---|---|---|---|---|
| A1 | Migration `0003`: `users`, `refresh_tokens`, `ingest_jobs`; bỏ `learners`; `sessions.user_id`; documents ownership | `alembic upgrade head` chạy; khớp DATA_CONTRACT v3 | 1 | ⬜ |
| A2 | Auth API: register/login/refresh(rotate)/logout/me | Test auth xanh; refresh cũ bị thu hồi | 1 | ⬜ |
| A3 | Ownership dependency + 404 (không 403) | User B đọc tài liệu A → 404; `require_admin` | 1 | ⬜ |
| A4 | Documents API: upload/list/get/delete/status/paragraphs | Upload PDF tạo job; list chỉ của mình + public | 2 | ⬜ |
| A5 | Docker db/backend/frontend (nginx) + volume + CI | `docker compose up` chạy full stack; CI xanh | 2 | ⬜ |
| A6 | UI `AuthProvider` + Login/Register/Library/UploadStatus | Đăng ký → login → upload → theo dõi tiến trình | 2 | ⬜ |
| A7 | Rate limit: login 5/phút/IP, upload 10/giờ/user | Vượt hạn → 429; có test | 5 | ⬜ |
| A8 | Audit log bảo mật + không lộ `password_hash`/`token_hash` | Test + log sự kiện auth | 5 | ⬜ |
| A9 | E2E Playwright toàn luồng | Login → upload → đọc → quiz → dashboard xanh | 5 | ⬜ |

## B — Ingest & dữ liệu (TV2)

| Mã | Việc | DoD (kiểm chứng) | Tuần | Trạng thái |
|---|---|---|---|---|
| B1 | Upload validation: magic bytes `%PDF-`, ≤ `MAX_UPLOAD_MB`, lưu UUID | Non-PDF → 422; >25MB → 413 | 2 | ⬜ |
| B2 | Validate scan/encrypted + quá `MAX_PAGES` **đồng bộ ở upload** | Scan/encrypted → 422; >100 trang → 422 (không tạo job) | 2 | ⬜ |
| B3 | PyMuPDF extract + normalize unicode/gạch nối | Đoạn/câu có offset ký tự | 2 | ⬜ |
| B4 | Tách đoạn/câu + `page_no`/`bbox` | Đoạn có `page_no`; câu offset đúng | 2 | ⬜ |
| B5 | Phát hiện bố cục cột + thứ tự đọc | PDF 2 cột ra câu đúng thứ tự (test 5 mẫu) | 2 | ⬜ |
| B6 | Chấm `intrinsic_score` bằng DeBERTa đóng băng + 6 đặc trưng → LR (D-32) | Unit test; score 0–1; level = argmax; confidence theo §4g | 3 | ⬜ |
| B7 | Job `stage/progress` + startup reaper + retry | `queued→processing→ready`; restart → `failed` rồi retry được | 2 | ⬜ |
| B8 | Script F1 trên eval set (arXiv + VOA, chia theo đoạn — D-30/D-31) | Báo cáo F1 + chạy được trong CI | 6 | ⬜ |

## C — Thích ứng (TV3)

| Mã | Việc | DoD (kiểm chứng) | Tuần | Trạng thái |
|---|---|---|---|---|
| C1 | Chốt event contract (enum + payload từng loại) | `docs/CONTRACTS/events.md`; schema validate | 3 | ⬜ |
| C2 | Event SDK frontend: scroll/visibility/focus/tab/selection/font/zoom | Ghi đủ loại sự kiện theo batch, gửi atomic | 4 | ⬜ |
| C3 | Baseline thời gian + dwell detection + lọc nhiễu | Unit test kịch bản khó/dễ/nhiễu | 4 | ⬜ |
| C4 | Scoring tín hiệu + ngưỡng 3–8 + phản hồi chỉnh ngưỡng | Test scoring; "khó" hạ, "không khó" nâng | 4 | ⬜ |
| C5 | Hàng đợi popup: 1/đoạn, điểm cao nhất, không đồng thời | Unit test queue | 4 | ⬜ |
| C6 | Logic quiz 2 vòng (đổi dạng nếu sai hết; hỏi lại nếu đúng một phần) | Test luật 2 vòng | 4 | ⬜ |
| C7 | Dashboard API: 4 chỉ số + trạng thái rỗng | API trả đúng số liệu | 5 | ⬜ |
| C8 | Unit test scoring/dwell/queue | CI xanh | 4 | ⬜ |

## D — Nội dung & UI học tập (TV4)

| Mã | Việc | DoD (kiểm chứng) | Tuần | Trạng thái |
|---|---|---|---|---|
| D1 | Gemini client + prompt templates + fallback CPU | Có mạng → Gemini; tắt mạng → fallback | 3 | ⬜ |
| D2 | Kiểm tra trích dẫn (normalize + similarity) + `is_valid` | Unit test đúng/sai citations | 3 | ⬜ |
| D3 | Quota/ngày/user + cache theo đoạn | Vượt quota → fallback + log; không sinh lại | 3 | ⬜ |
| D4 | Reader UI: PDF gốc song song + text tô màu theo level | Trang PDF + đoạn tô màu; đồng bộ trang | 3 | ⬜ |
| D5 | UI popup + Support panel (tóm tắt → diễn giải) | Có/không/bỏ qua; hiện trích câu nguồn | 4 | ⬜ |
| D6 | UI quiz 2 vòng + hiện nguyên văn câu nguồn khi sai | Luồng quiz chạy; sai hiện câu nguồn | 4 | ⬜ |
| D7 | UI Dashboard + Profile | Đủ 4 chỉ số + trạng thái rỗng | 5 | ⬜ |
| D8 | Overlay debug `?debug=1` | Hiện điểm tín hiệu | 5 | ⬜ |
| D9 | Eval-lite (F1 + usability 3–5 người) + báo cáo gọn | Số liệu + báo cáo + demo tài liệu thứ 9 | 6 | ⬜ |

## Mô tả công việc chi tiết (A1–D9)

> Bảng trên là chỉ mục; dưới đây là **việc cụ thể** từng task (bám plan + `docs/DATA_CONTRACT.md` + `docs/CONTRACTS/`).
> File/tên đã chốt ở `docs/PROJECT_STRUCTURE.md`; không tự tạo tên khác.

### A — Nền tảng & Auth (TV1)

**A1 — Migration 0003 + schema v3**
- Baseline hiện **chỉ có `0001_initial_schema`** (khi reset đã xoá `0002`/`0003`). Tạo `alembic/versions/0003_product_auth_upload.py` với `down_revision` trỏ tới head thực tế (`0001_initial_schema`) — hoặc khôi phục `0002_content_and_constraints` trước rồi mới `0003`; cập nhật lại `docs/DATA_CONTRACT.md` cho khớp chuỗi migration thực tế.
- Bảng mới:
  - `users`: `email` UNIQUE lowercase, `password_hash`, `display_name`, `role` enum `learner|admin`, `is_active`, `reading_speed_wpm`, `threshold` CHECK 3–8, `ai_generation_count`, `ai_generation_reset_at`, `created_at`, `updated_at`.
  - `refresh_tokens`: `user_id` FK CASCADE, `token_hash` UNIQUE, `expires_at`, `revoked_at`, `created_at`.
  - `ingest_jobs`: `document_id` FK, `user_id` FK, `status` enum `queued|processing|ready|failed`, `stage`, `progress` 0–100, `error`, `attempts`, `started_at`, `finished_at`, `created_at`.
- Sửa: bỏ `learners`; `sessions.learner_id` → `user_id` FK CASCADE + thêm `session_no`; `documents` thêm `owner_id` (FK SET NULL), `visibility`, `status`, `original_filename`, `size_bytes`, `storage_path` + index `(owner_id, status)`; `paragraphs` thêm `page_no` NOT NULL, `bbox` jsonb; đổi `difficulty_level` → `intrinsic_level`.
- Cập nhật `app/models.py` khớp; sinh lại `docs/schema.md|dbml|sql`; chạy `upgrade head`, `downgrade -1`, `upgrade head`.

**A2 — Auth API**
- `app/core/security.py`: hash/verify argon2, tạo/verify JWT HS256 (access 15m).
- `app/schemas/auth.py`: `RegisterIn`, `LoginIn`, `TokenOut`, `UserOut`.
- `app/api/auth.py`: `register` (email trùng → 409), `login` (trả access trong body + `Set-Cookie` refresh httpOnly/SameSite=Lax/path `/api/auth`), `refresh` (rotate: thu hồi token cũ, phát mới), `logout` (revoke + xoá cookie), `me`.
- Không trả `password_hash`/`token_hash`; test refresh cũ bị thu hồi → 401.

**A3 — Ownership dependency**
- `app/core/deps.py`: `get_db`, `get_current_user` (Bearer), `require_admin` (403), `get_owned_document`/`get_owned_session` (owner hoặc `visibility=public`, sai → **404**).
- Test: user B `GET` document của A → 404.

**A4 — Documents API**
- `app/api/documents.py` + `app/schemas/documents.py`.
- `POST /api/documents` (multipart `file`, optional `title`): validate (B1/B2), lưu `STORAGE_ROOT/<user_id>/<doc_id>.pdf`, tạo `documents` (`status=pending`) + `ingest_jobs` (`queued`), đẩy `run_ingest(job_id)` qua `BackgroundTasks`, trả `{document_id, job_id}`.
- `GET /api/documents` (own + public, `?limit=&offset=` → `{items,total}`), `GET/DELETE /{id}`, `GET /{id}/status` (stage/progress/error), `GET /{id}/paragraphs` (`intrinsic_score`/`intrinsic_level`).

**A5 — Docker & CI**
- `docker-compose.yml`: thêm `backend` (build, chạy `alembic upgrade head` rồi uvicorn) + `frontend` (nginx proxy `/api`) + volume `uploads`.
- `Dockerfile` backend/frontend; CI thêm service PostgreSQL cho test backend; README cập nhật `docker compose up --build`.

**A6 — UI Auth / Library / Upload**
- Thêm deps: `react-router-dom`, `@tanstack/react-query`, `zod`, `react-hook-form`.
- `src/api/{client,auth,documents}.ts`, `src/auth/AuthProvider.tsx` (access trong memory, tự refresh khi 401, logout khi refresh fail).
- `src/pages/{Layout,Login,Register,Library,UploadStatus}.tsx` + `src/components/{UploadDropzone,JobProgress}.tsx`; routes theo plan §9 (auth guard).

**A7 — Rate limit**: `slowapi` login 5/phút/IP, upload 10/giờ/user → 429; có test.

**A8 — Audit log & che dữ liệu nhạy cảm**: ghi `logs` sự kiện auth (login fail/success, refresh revoke); test không lộ `password_hash`/`token_hash`.

**A9 — E2E Playwright**: `playwright.config.ts` + `e2e/*.spec.ts` chạy luồng login → upload → đọc → quiz → dashboard; gắn CI.

### B — Ingest & dữ liệu (TV2)

**B1 — Upload validation**: kiểm tra magic bytes `%PDF-`; `size > MAX_UPLOAD_MB` → 413; tên lưu UUID, chặn path traversal.

**B2 — Validate scan/encrypted/MAX_PAGES (đồng bộ ở upload)**: mở bằng PyMuPDF; encrypted → 422; không có text layer → 422; `pages > MAX_PAGES (100)` → 422; **không tạo job**.

**B3 — Extract + normalize** (`app/services/extract.py`): trích text theo trang bằng PyMuPDF; chuẩn hoá unicode, gộp dòng, xử lý gạch nối cuối dòng.

**B4 — Tách đoạn/câu + page_no/bbox** (`app/services/segment.py`): đoạn có `page_no`, `bbox` jsonb, `char_start/char_end`; câu bằng spaCy `en_core_web_sm` + offset ký tự trong đoạn.

**B5 — Detect bố cục cột**: phát hiện 1/2 cột, trích theo đúng thứ tự đọc; test 5 PDF mẫu.

**B6 — Chấm độ khó** (`app/services/difficulty.py` + `difficulty_model.py`): `deberta-v3-xsmall` **đóng băng** (embedding 384d) + 6 đặc trưng bề mặt → **Logistic Regression 3 lớp** train trên 400 nhãn người (**D-32 khôi phục D-23**); TF-IDF đã loại; lọc đoạn không phải văn xuôi trước khi chấm; fallback = bề mặt+LR (0.741) khi thiếu torch, rồi Fog. Đầu ra theo **§4g** (level=argmax, score=E[lớp], confidence, model_used). Xem `plan/difficulty-subsystem.md`.
> **Chi tiết đầy đủ: `plan/difficulty-subsystem.md`** — trạng thái chốt 2026-11-24 (§0.2b), định nghĩa đầu ra (§4g), artifact `data/calibration/`, việc con **B6.1–B6.13 / B8.0–B8.4**. Quyết định D-14…D-32.

**B7 — Job stage/progress + reaper + retry**: cập nhật `stage`/`progress` mỗi bước và commit theo stage; startup reaper đánh dấu job quá hạn → `failed`; endpoint retry reset `queued`.

**B8 — Script F1**: `scripts/eval_f1.py` đọc `data/labels/*.csv`, **chia test theo đoạn + group theo tài liệu (D-30)**, chạy bộ chấm, in precision/recall/F1-macro (+ CI) và F1 theo từng tài liệu test; chạy được trong CI.
> **Chi tiết đầy đủ: `plan/difficulty-subsystem.md`** mục 7 (B8.0 thu VOA + reflow theo D-31, B8.1 rubric + mẫu 400 đoạn, B8.2 gán nhãn 2 người, B8.3 script F1 + bootstrap CI, B8.4 nối CI).

### C — Thích ứng (TV3)

**C1 — Event contract**: chốt payload theo `docs/CONTRACTS/events.md`; viết Pydantic schema validate từng `event_type` (dùng cho endpoint A).

**C2 — Event SDK** (`src/lib/events.ts`): IntersectionObserver (visibility ratio), scroll %, focus/blur, tab visibility, selection, font-size/zoom, dwell; gom batch ≤200, gửi atomic, queue khi offline.

**C3 — Baseline thời gian + dwell**: `baseline_ms` theo số từ + wpm (clamp 120–350), `dwell_ms`, `ratio`; lọc nhiễu (ẩn tab, mất focus, cắt `DWELL_CAP_RATIO`); unit test khó/dễ/nhiễu.

**C4 — Scoring + ngưỡng** (`app/services/scoring.py`): trọng số tín hiệu (rời khung nhìn/tab, chọn lại từ, đọc lại, cỡ chữ, bỏ dở) → điểm; ngưỡng 3–8 cập nhật theo feedback ("khó" hạ, "không khó" nâng) bằng `SELECT ... FOR UPDATE`; test.

**C5 — Hàng đợi popup**: 1 popup/lúc, 1 lần/đoạn, chọn điểm cao nhất; unit test queue.

**C6 — Logic quiz 2 vòng** (`app/services/quiz.py`): sai hết vòng 1 → vòng 2 đổi dạng; đúng một phần → giữ dạng hỏi lại; dừng sau 2 vòng; ghi đoạn "chưa nắm"; chấm `strip().lower()`.

**C7 — Dashboard API** (`app/services/dashboard.py`): 4 chỉ số (đoạn đã đọc, tỉ lệ đúng, thuật ngữ đã tra, đoạn chưa nắm) + trạng thái rỗng.

**C8 — Unit test** scoring/dwell/queue → CI xanh.

### D — Nội dung & UI học tập (TV4)

**D1 — Gemini + fallback** (`app/services/generate.py`): prompt templates (summary/explanation/term/quiz kèm yêu cầu citation), client Gemini `gemini-2.0-flash` (retry/rate-limit); fallback CPU: sumy/TextRank (tóm tắt), spaCy template (quiz), từ điển (term); `model="fallback"`.

**D2 — Kiểm tra trích dẫn** (`app/services/citations.py`): chuẩn hoá khoảng trắng/dấu/unicode/gạch nối + similarity ≥ ngưỡng; gán `is_valid`; test đúng/sai.

**D3 — Quota + cache**: đếm `ai_generation_count` theo ngày (`ai_generation_reset_at` UTC); 25 batch (~200 đoạn)/ngày/user; vượt → fallback + log; cache `contents` + partial unique index (không sinh lại).

**D4 — Reader UI** (`src/pages/Reader.tsx`, `src/components/ReaderPane.tsx`, `src/api/contents.ts`): PDF gốc (react-pdf) trái + text phải (header "Đoạn N · trang X", badge độ khó + điểm, tô màu theo `intrinsic_level`); đồng bộ cuộn/đổi trang theo `page_no`/`bbox`.

**D5 — Popup + Support panel** (`src/components/SupportPanel.tsx`): popup Có/Không/Bỏ qua; Support 2 bước (tóm tắt → diễn giải), citation bấm → cuộn/tô câu nguồn; `is_valid=false` → ẩn/cảnh báo.

**D6 — Quiz UI** (`src/components/QuizPanel.tsx`): 3 dạng (điền khuyết/đúng-sai/nối); sai hiện nguyên văn `source_sentence`; luật 2 vòng do C cung cấp.

**D7 — Dashboard + Profile UI** (`src/pages/Dashboard.tsx`, `src/components/DashboardCards.tsx`, `src/pages/Profile.tsx`): 4 chỉ số + chọn phiên + trạng thái rỗng; Profile sửa tên/ngưỡng 3–8/wpm + lịch sử phiên.

**D8 — SignalOverlay** (`src/components/SignalOverlay.tsx`): `?debug=1` hiện điểm tín hiệu từng đoạn, ngưỡng hiện tại, dwell ratio, lý do popup.

**D9 — Eval-lite + báo cáo gọn**: chạy F1 trên 8 tài liệu có nhãn + usability 3–5 người; tổng hợp số liệu; viết `docs/REPORT_OUTLINE.md` (báo cáo gọn); demo tài liệu thứ 9 chưa gán nhãn.

## Kế hoạch giao full (W1–W6)

Giao **toàn bộ backlog A1–D9** theo owner; mỗi người nhận trọn workstream. Tất cả task bắt đầu ở ⬜.

| Tuần | TV1 (A) | TV2 (B) | TV3 (C) | TV4 (D) |
|---|---|---|---|---|
| **1** | A1, A2, A3 | B1, B3 | C1, C3 | D1, D2 |
| **2** | A4, A5, A6 | B2, B4, B7 | C3 xong, C4 | D1/D2 xong, D3, D4 |
| **3** | hỗ trợ tích hợp | B5, B6 | C4 xong, chuẩn bị C2 | D3 xong, D4 xong |
| **4** | integration smoke | B6 xong, B7-retry | C2, C5, C6 | D5, D6 |
| **5** | A7, A8, A9, deploy | B8 bắt đầu | C7, C8 | D7, D8 |
| **6** | deploy + CI + buffer | B8 xong | fix/buffer | D9 + báo cáo |

### Nhận theo thành viên

**TV1 (A)** — sở hữu A1–A9 + việc xuyên suốt
- Nhận: **A1–A9**.
- Kiêm: **B0.8 fixtures, board/milestone, CI, Docker deploy, integration smoke, review contract**.
- Ưu tiên: A1–A3 tuần 1; A4–A6 tuần 2; A7–A9 tuần 5; deploy tuần 5–6.

**TV2 (B)** — sở hữu B1–B8
- Nhận: **B1–B8**.
- Ưu tiên: B1/B3 tuần 1; B2/B4/B7 tuần 2; B5/B6 tuần 3; B7-retry tuần 4; B8 tuần 5–6.

**TV3 (C)** — sở hữu C1–C8
- Nhận: **C1–C8**.
- Ưu tiên: C1/C3 tuần 1–2; C4 tuần 2–3; C2/C5/C6 tuần 4; C7/C8 tuần 5.

**TV4 (D)** — sở hữu D1–D9
- Nhận: **toàn bộ D1–D9**.
- Ưu tiên: D1/D2 tuần 1–2; D3/D4 tuần 2–3; D5/D6 tuần 4; D7/D8 tuần 5; D9 tuần 6.

**Hỗ trợ chéo khi rảnh (không đổi owner):**
- A hỗ trợ D4/D7 phần khung UI/platform.
- C hỗ trợ D8 (overlay điểm tín hiệu).
- B hỗ trợ A4/D4 khi cần dữ liệu đoạn/trang.

### Điều kiện bắt đầu task
- Bắt đầu khi **dependency đã hoàn thành**; nếu chưa, dùng fixtures/fallback để không ngồi chờ.
- Mỗi task phải có issue + branch theo mã (`feature/B5-...`), DoD lấy từ bảng trên.
- Xong task → cập nhật ✅ trên board **và** trong file này.
- Đổi contract → PR vào `docs/CONTRACTS/` + báo nhóm; không tự sửa.

## Đặc tả giao diện (UI) — cho người nhận việc

> Nguồn: plan §9 + `docs/CONTRACTS/`. Mỗi màn ghi rõ **task phụ trách**, thành phần, hành vi, trạng thái, DoD.
> Component theo plan §12: `UploadDropzone`, `JobProgress`, `ReaderPane`, `SupportPanel`, `QuizPanel`, `DashboardCards`, `SignalOverlay`.

### Bảng màn hình → task

| Màn | Route | Task | Owner |
|---|---|---|---|
| Đăng nhập | `/login` | A6 | TV1 |
| Đăng ký | `/register` | A6 | TV1 |
| Thư viện | `/library` | A6 (+A4 API) | TV1 |
| Tiến trình upload | `/documents/:id/status` | A6 + B7 | TV1 + TV2 |
| Trình đọc | `/documents/:id/read` | D4 (+C2/C5/C6, D5/D6) | TV4 |
| Dashboard | `/dashboard` | D7 (+C7 API) | TV4 |
| Hồ sơ | `/profile` | D7 | TV4 |
| Debug overlay | `?debug=1` | D8 | TV4 |

### Khung chung
- **Topbar** sau đăng nhập: tên app · nav **Thư viện** / **Hồ sơ** · **Đăng xuất**.
- **Auth guard**: chưa đăng nhập → `/login`; access token trong memory; gặp 401 tự refresh, refresh fail → logout.
- **Layout auth** riêng (không topbar).
- Dùng lại: `card`, `badge` trạng thái, `progress`, `dropzone`; màu độ khó: xanh = dễ, vàng = vừa, đỏ = khó.

### 1. Đăng nhập / Đăng ký (A6 — TV1)
- **Login**: email, mật khẩu, nút "Đăng nhập", link "Chưa có tài khoản?".
- **Register**: tên hiển thị (tuỳ chọn), email, mật khẩu (≥8), nút "Tạo tài khoản".
- Hành vi: nút disabled + "Đang đăng nhập…"/"Đang tạo tài khoản…" khi gửi; lỗi hiện dưới form (sai mật khẩu, email trùng); thành công → `/library`.
- **DoD**: đăng ký → login → vào thư viện; lỗi 401/409 hiển thị đúng `detail`.

### 2. Thư viện (A6 — TV1)
- **UploadDropzone**: kéo–thả/chọn PDF, ô "Tiêu đề (tuỳ chọn)", nút "Tải lên".
- **Danh sách**: tiêu đề, tên file, số trang, **badge** (Đang chờ/Đang xử lý/Sẵn sàng/Lỗi); hành động: `ready` → **Đọc**, chưa xong → **Tiến trình**, (tuỳ chọn) **Xoá**.
- Trạng thái: loading / rỗng ("Chưa có tài liệu nào…") / lỗi.
- **DoD**: upload xong chuyển sang màn tiến trình; chỉ thấy tài liệu của mình.

### 3. Tiến trình upload (A6 + B7 — TV1/TV2)
- **JobProgress**: thanh % + nhãn bước `extract → segment → generate → ready`.
- Poll 2s khi `queued/processing`; dừng khi `ready/failed`; `failed` hiện `error` + **Thử lại**.
- **DoD**: thấy tiến trình đổi theo job; `ready` → nút **Mở tài liệu**.

### 4. Trình đọc (`/documents/:id/read`) — D4 (TV4), core
**Bố cục 2 cột**
- Trái: **PDF gốc** (react-pdf) + điều hướng trang + zoom.
- Phải: **văn bản trích xuất**, mỗi đoạn (`article`) có header "Đoạn N · trang X", text, badge độ khó + điểm.
- **Đồng bộ** cuộn/đổi trang theo `page_no`/`bbox`.
- **Tô màu** đoạn theo `intrinsic_level`.

**Thanh công cụ**
- Quay lại · tên tài liệu · **công tắc Adaptive** · cỡ chữ · zoom · tiến độ trang.

**Ghi nhận hành vi — C2 (TV3), ẩn UI**
- `IntersectionObserver` (đoạn đang xem + visibility ratio), scroll %, focus/blur, tab visibility, selection, font-size/zoom, dwell.
- Gửi **batch atomic** (`docs/CONTRACTS/events.md`).

**Popup thích ứng — C5 (queue) + D5 (UI)**
- 1 popup/lúc, 1 lần/đoạn; đặt cạnh đoạn/góc dưới.
- Nội dung: "Đoạn này có vẻ khó. Bạn cần hỗ trợ?" · **Có / Không / Bỏ qua**.
- "Có" → mở Support; "Không" → tăng ngưỡng; "Bỏ qua" → giữ nguyên.

**SupportPanel — D5 (TV4)**
- Bước 1 **Tóm tắt**; bước 2 **Diễn giải đơn giản hơn**.
- Mỗi ý có **citation**; bấm citation → cuộn/tô đúng câu nguồn.
- `is_valid=false` → ẩn hoặc cảnh báo "chưa kiểm chứng".

**QuizPanel — C6 (logic) + D6 (UI)**
- 3 dạng: điền khuyết / đúng-sai / nối.
- Sai → hiện **nguyên văn `source_sentence`**.
- Vòng 1 sai hết → vòng 2 **đổi dạng**; đúng một phần → hỏi lại; tối đa 2 vòng.

**SignalOverlay — D8 (TV4)**
- `?debug=1`: điểm tín hiệu từng đoạn, ngưỡng hiện tại, dwell ratio, lý do popup.

- **DoD**: đọc → popup → hỗ trợ có trích dẫn → quiz 2 vòng chạy end-to-end; PDF và text đồng bộ trang.

### 5. Dashboard (D7 + C7 — TV4/TV3)
- **DashboardCards**: đoạn đã đọc · tỉ lệ đúng · thuật ngữ đã tra · đoạn chưa nắm.
- Chọn phiên để xem theo phiên; **trạng thái rỗng**: "Chưa có dữ liệu phiên…".
- **DoD**: đủ 4 chỉ số + trạng thái rỗng.

### 6. Hồ sơ (D7 — TV4)
- Hiển thị/sửa: tên hiển thị, **ngưỡng 3–8**, **tốc độ đọc (wpm)**, vai trò.
- **Lịch sử phiên** (phiên, tài liệu, thời gian, adaptive bật/tắt).
- Lưu + thông báo thành công/lỗi.
- **DoD**: đổi ngưỡng/tốc độ lưu được, hiển thị lại đúng.

### Quy ước trạng thái & chất lượng UI
- Mọi màn có **loading / rỗng / lỗi**; lỗi lấy `detail` API, tiếng Việt thân thiện.
- Hành động nguy hiểm (xoá tài liệu) phải **xác nhận**.
- Nút/ô nhập có label, thao tác được bằng bàn phím; không khoá cứng chiều rộng (hỗ trợ ≥1280px, thu gọn được).
- Không hiển thị `password_hash`/`token_hash` hay dữ liệu người khác.

## Phụ thuộc chính

- B2/B5 xong trước D4 (Reader cần text/trang đúng).
- C1 xong trước C2–C5; C4/C5 xong trước D5.
- D1–D3 xong trước D5/D6.
- A9 (E2E) sau khi C6 + D6 xong.
- Tuần 1–2: A + B chạy trước; C/D dùng `data/fixtures/` để không phải chờ.

## Chung đã chốt

- Ranh giới tích hợp, nguyên tắc phối hợp, trạng thái code, quyết định và hợp đồng: **`docs/SHARED_LOCKED.md`**.
- Cấu trúc file & quyền sở hữu: **`docs/PROJECT_STRUCTURE.md`**.
- Không giả định task nào đã xong; trạng thái thực tế của repo do A kiểm tra và cập nhật khi giao việc.

## Lịch sử

Bản đồ án cũ chia theo WP0–WP11 (xem `plan/Ke hoach trien khai chi tiet.md`), **88,25 person-days** (78,5 ngày công theo việc + phần ×2 người), không auth. Bản sản phẩm thay bằng workstream A–D và mốc 6 tuần trong `plan/product-web-app.md`.
