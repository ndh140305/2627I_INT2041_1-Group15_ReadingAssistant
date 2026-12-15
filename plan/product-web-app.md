# Plan chính thức: Web sản phẩm đọc hiểu (auth + tự upload PDF)

> **Bản này thay thế** `plan/Ke hoach trien khai chi tiet.md` (bản đồ án 8 tài liệu, không auth).
> File cũ **giữ lại làm tham chiếu học thuật** (corpus, rubric gán nhãn, khung báo cáo), nhưng không còn là kế hoạch triển khai.
> Sau khi plan được duyệt: cập nhật repo theo mục 14.

## 1. Sản phẩm là gì

Một web app cho người đọc tài liệu tiếng Anh: **đăng ký/đăng nhập → tải PDF của mình lên → web xử lý → hỗ trợ đọc hiểu thích ứng → quiz → dashboard**.

Người dùng thấy được:
1. **Thư viện** tài liệu của mình + trạng thái xử lý.
2. **Upload** PDF (kéo–thả), thấy tiến trình theo từng bước.
3. **Đọc**: trang PDF gốc mở song song, text trích xuất được tô màu theo độ khó.
4. **Hỗ trợ thích ứng**: app tự phát hiện đoạn khó từ hành vi (dừng lâu, rời tab, đọc lại, bôi đen) → popup → tóm tắt → diễn giải đơn giản, kèm trích dẫn câu nguồn.
5. **Quiz 2 vòng** (điền khuyết / đúng-sai / nối), hiện nguyên văn câu nguồn khi sai.
6. **Dashboard**: đoạn đã đọc, tỉ lệ đúng, thuật ngữ đã tra, đoạn chưa nắm.
7. **Hồ sơ**: ngưỡng cá nhân hóa, lịch sử phiên.

Không phải sản phẩm này: OCR bản scan, chia sẻ tài liệu, mobile app, thanh toán, HA/multi-region.

## 2. Khác biệt với plan cũ

| | Plan cũ (đồ án) | Plan mới (sản phẩm) |
|---|---|---|
| Tài liệu | 8 PDF cố định do nhóm nạp | Người dùng tự upload, nhiều tài liệu |
| Danh tính | Ẩn danh theo thiết bị | Email + mật khẩu, JWT + refresh |
| Dữ liệu | Dùng chung | Cách ly theo user, kiểm tra ownership |
| Nạp tài liệu | Script CLI | API upload + job nền + tiến trình + retry |
| Sinh nội dung | Sinh sẵn một lần | Sinh nền theo tài liệu, hạn mức/user, fallback CPU |
| Đánh giá | Kappa + usability đầy đủ | **Báo cáo gọn**: giữ 8 tài liệu + nhãn làm eval set, chạy F1 offline |

Quyết định đã chốt: **email+mật khẩu** · **PDF text-layer, tự xử lý 1–2 cột, từ chối scan** · **sinh nền bằng `BackgroundTasks` + bảng `ingest_jobs`**.

## 3. Kiến trúc

```
Browser (React + Router + TanStack Query)
   │  Bearer access token (15m, giữ trong memory) + refresh cookie httpOnly (7d)
   ▼
FastAPI ── auth ── documents ── sessions/events ── contents/quizzes ── dashboard
   │                  │
   │                  └─ BackgroundTasks: ingest + generate → cập nhật ingest_jobs
   ▼
PostgreSQL                       Volume: data/uploads/<user_id>/<doc_id>.pdf
   │
   └─ Gemini API (chính) + fallback CPU (sumy / spaCy template / từ điển)
```

Nguyên tắc bất biến: **mọi truy vấn tài liệu/session phải lọc `owner_id`**; không endpoint nào trả dữ liệu người khác.

## 4. Schema (migration `0002_product_auth_upload`)

> Repo chỉ còn `0001_initial_schema` (0002/0003 cũ đã xóa). Migration mới nối `down_revision = "0001"` và đặt tên **`0002`**, không nhảy số.

### Bảng mới
- **`users`**: `id`, `email` UNIQUE (lowercase), `password_hash` (argon2), `display_name`, `role` enum (`learner`,`admin`), `is_active`, `reading_speed_wpm`, `threshold` (CHECK 3–8, default 4), `ai_generation_count`, `ai_generation_reset_at`, `created_at`, `updated_at`.
- **`refresh_tokens`**: `id` (lookup key), `user_id` FK, `secret_hash` (**SHA-256**, không argon2 — phải tra cứu được), `expires_at`, `revoked_at`, `replaced_by_id` (nullable, phát hiện reuse), `created_at`.
  - Token cấp cho client = `"{id}.{secret}"`; server tách `id` → lấy row → so SHA-256(`secret`). Không lưu token thô.
- **`ingest_jobs`**: `id`, `document_id` FK, `user_id` FK, `status` enum (`queued`,`processing`,`ready`,`failed`,`cancelled`), `stage`, `progress` 0–100, `error`, `attempts`, `started_at`, `finished_at`, `created_at`.
- **`contents`** (cache nội dung theo đoạn, không theo session): `id`, `paragraph_id` FK, `type` enum (`summary`,`explanation`,`term`,`quiz`), `payload` jsonb (schema theo `docs/CONTRACTS/content`), `citation` text, `is_valid` bool, `model` (vd `gemini-...` hoặc `cpu-fallback`), `created_at`.
  - Partial unique index `(paragraph_id, type) WHERE is_valid` → không sinh lại; content `is_valid=false` không chặn sinh mới.
  - `suggestions` (session) chỉ lưu nội dung đã hiển thị cho người đọc, tham chiếu `content_id` nullable hoặc copy text.

### Sửa bảng hiện có
- **Bỏ `learners`**, gộp hồ sơ vào `users`; `sessions.learner_id` → **`sessions.user_id`**.
- **`documents`** thêm: `owner_id` FK users nullable (**MVP luôn NOT NULL khi insert qua API**; nullable chỉ để chừa chỗ, D-02 chưa seed public), `visibility` enum (`private`,`public`) default `private`, `status` enum (`pending`,`processing`,`ready`,`failed`), `original_filename`, `size_bytes`, `storage_path`.
  - Dedupe: **unique `(owner_id, sha256)`** — upload trùng → trả document cũ, không tạo job mới.
- **`paragraphs`** thêm: `page_no` NOT NULL, `bbox` jsonb nullable. Đổi `difficulty_level` → **`intrinsic_level`** (điểm máy).
  - **Nhãn người không vào DB runtime**; chỉ ở `data/labels/*.csv` cho script đánh giá. Cấm UI đọc nhãn.
- **`suggestions`** thêm: `content_id` FK `contents` nullable, `feedback` enum (`helpful`,`unhelpful`) nullable (phục vụ dashboard "đoạn chưa nắm").
- **`quizzes`** thêm unique `(session_id, paragraph_id, round_no)`; `answer` lưu đáp án đúng, không lưu đáp án người dùng (chỉ `is_correct`).
- Index: `documents(owner_id, status)`, `documents(owner_id, sha256)` unique, `ingest_jobs(document_id)`, `ingest_jobs(status)`, `refresh_tokens(user_id)`, `users(email)`, `contents(paragraph_id, type)` unique partial `WHERE is_valid`, `quizzes(session_id, paragraph_id, round_no)` unique.

> Sau migration: sinh lại `docs/schema.md`, `schema.dbml`, `schema.sql`; cập nhật `docs/DATA_CONTRACT.md`. Test migration phải chạy trên PostgreSQL (không SQLite).

## 5. API v1

> **Ownership bắt buộc ở mọi endpoint dưới đây** (`get_current_user` + lọc qua `documents.owner_id` hoặc `sessions.user_id`). Truy cập chéo → **404**. Riêng `/api/auth/*` và `/api/health` là công khai.

**Auth** `/api/auth`: `register`, `login` (access + Set-Cookie refresh), `refresh`, `logout`, `me`.

**Documents** `/api/documents`:
- `POST /` multipart → `{document_id, job_id}`. Trùng `sha256` của chính owner → trả `{document_id, job_id: null, deduplicated: true}`, không tạo job.
- `GET /?limit=20&offset=0` (**chỉ của mình**; `visibility=public` chưa có endpoint/seed — D-02) · `GET /{id}` · `DELETE /{id}` · `GET /{id}/status` · `GET /{id}/paragraphs?limit=50&offset=0`
- `DELETE /{id}`: set job đang chạy → `cancelled`, cascade DB, `unlink` file (D-04). Job tự kiểm tra document còn tồn tại trước mỗi bước và dừng nếu đã xóa.

**Học tập**:
- `GET /api/paragraphs/{id}` (đoạn + câu + contents; kiểm tra `paragraph → document.owner_id`).
- `POST /api/sessions` (kèm `adaptive_enabled`) · `POST /api/sessions/{id}/events` (**atomic**, D-08) · `GET /api/sessions/{id}/dashboard`
- `POST /api/suggestions/{id}/feedback` · `POST /api/quizzes` · `POST /api/quizzes/{id}/answer`

**Quiz 2 vòng (chốt logic):**
- `POST /api/quizzes` body `{session_id, paragraph_id, round_no}`; server sinh từ `contents` đã có, không gọi AI lại.
- Vòng 1: 1 câu (fill_blank/true_false/matching). Sai → vòng 2 sinh 1 câu cùng `paragraph_id`, hiện `source_sentence`; đúng → kết thúc.
- `POST /api/quizzes/{id}/answer` body `{answer}`; server so khớp: fill_blank chuẩn hóa lowercase + gộp khoảng trắng + bỏ dấu câu cuối câu; true_false so boolean; matching so map cặp. Trả `{is_correct, source_sentence}`.
- Mỗi `(session_id, paragraph_id, round_no)` là duy nhất (unique index) để chống double-submit.

**Profile**: `GET/PATCH /api/me/profile` (PATCH threshold dùng optimistic check `updated_at` / `WHERE threshold = old` để tránh lost-update).
**Admin tối giản** (role guard, không UI): `GET /api/admin/jobs`, `GET /api/admin/users` · chỉ metadata, không trả nội dung file.

## 6. Pipeline ingest

```
validate (magic bytes, ≤25MB, ≤100 trang, không mã hóa)
 → lưu file
 → PyMuPDF trích text theo trang
 → phát hiện bố cục cột + trích theo cột
 → tách đoạn (page_no, bbox, offsets) → tách câu
 → intrinsic_score 0–1 → intrinsic_level 3 mức
 → ghi DB
 → sinh nội dung theo lô 8 đoạn (summary/explanation/term/quiz)
 → kiểm tra trích dẫn (similarity ≥ ngưỡng) → is_valid
 → ready
```

- Cập nhật `stage/progress` mỗi bước; lỗi → `failed` + `error` + **retry** được.
- **Execution model (chốt):** `run_ingest(job_id)` là **hàm sync**, chạy qua threadpool của `BackgroundTasks`, không phải `async def` gọi PyMuPDF/spaCy/sumy trực tiếp. Mỗi job **tự mở DB session riêng** (không dùng session của request đã đóng) và đóng trong `finally`.
- **Retry idempotent:** trước khi ghi, xóa `paragraphs`/`sentences`/`contents` cũ của document trong **cùng transaction** rồi ghi lại; hoặc upsert theo `(document_id, ordinal)`. Không được để `uq_paragraph_doc_ordinal` nổ khi retry.
- Giới hạn: tối đa `MAX_PAGES` = 100 trang (vượt → **422**); tối đa 400 đoạn/tài liệu (vượt → cắt phần dư, ghi cảnh báo vào `jobs.error` dạng non-fatal); 1 job/tài liệu tại một thời điểm.
- **Phủ nội dung (chốt 60 vs 400):** sinh trước cho **top-60 đoạn theo `intrinsic_score`** (ưu tiên đoạn khó); các đoạn còn lại **sinh lazy on-demand** khi người dùng mở đoạn đó, trừ quota (D-01). Nếu hết quota → fallback CPU; nếu fallback lỗi → UI hiện "chưa có hỗ trợ cho đoạn này", không chặn đọc.
- **LLM trả schema hỏng / thiếu trích dẫn:** không lưu content rác; chuyển ngay sang fallback CPU. Chỉ ghi `contents` khi parse được schema và `similarity ≥ ngưỡng`; ngược lại `is_valid = false` và UI không hiển thị (không hiện câu sai).
- **Giới hạn đã biết:** `BackgroundTasks` chạy trong process API; restart giữa chừng → job treo. Giảm thiểu: startup reaper đánh dấu job quá hạn (`processing` quá `JOB_TIMEOUT_MINUTES`) `failed`, cho retry. Job kiểm tra document còn tồn tại trước mỗi bước (phục vụ `DELETE`). Tách `run_ingest(job_id)` để sau này đổi Celery không đổi API.
- Từ chối rõ **ngay ở upload (đồng bộ, không đẩy sang job nền):** PDF scan (không text layer) → 422; PDF mã hóa → 422; file không phải PDF → 422; quá `MAX_UPLOAD_MB` → 413.

## 7. Sinh nội dung & chi phí

- Gemini chính, fallback CPU khi offline/hết quota.
- Cache theo `contents` + partial unique index → không sinh lại.
- Hạn mức/ngày/user: **mặc định 25 batch (≈200 đoạn)/ngày**, reset theo `ai_generation_reset_at` (UTC); vượt → fallback + log (`docs/DECISIONS.md` D-01).
- **Prompt injection**: nội dung PDF là dữ liệu, không phải chỉ dẫn; system prompt cố định; output theo schema.

## 8. Auth & bảo mật

- argon2 hash; PyJWT HS256; access 15 phút; refresh 7 ngày lưu **SHA-256 của secret** (xem §4), rotate mỗi lần refresh, thu hồi khi logout.
  - **Reuse detection:** refresh với token đã rotate/thu hồi → 401 + revoke toàn bộ token của user (giả định bị đánh cắp).
- Refresh cookie `httpOnly` + `Secure` (HTTPS) + `SameSite=Lax`, `Path=/api/auth`; access token **không** lưu localStorage.
- **Same-origin (chốt):** dev dùng Vite proxy `/api` → backend; prod phục vụ FE + API qua cùng nginx origin. Vì vậy `SameSite=Lax` gửi được cookie mà không cần `SameSite=None`. Không gọi API khác origin từ browser.
- `get_current_user`, `require_admin`; thiếu quyền trả **404** (không 403) để tránh dò id; áp cho mọi endpoint có `{id}`.
- Upload: giới hạn size/trang, magic bytes + parse, tên lưu UUID, chặn path traversal.
- Rate limit: login 5/phút/IP, upload 10/giờ/user. **Key theo `X-Forwarded-For`** khi có proxy (`uvicorn --proxy-headers --forwarded-allow-ips=...`), nếu không mọi request sau nginx bị coi là cùng 1 IP.
- CORS allowlist; secret từ env; không trả `password_hash`/`token_hash`; audit vào `logs`.

## 9. Frontend

- Thêm: `react-router-dom`, `@tanstack/react-query`, `react-pdf`, `zod`, `react-hook-form`.
- Routes: `/login`, `/register`, `/library`, `/documents/:id/status`, `/documents/:id/read`, `/dashboard`, `/profile`.
- `AuthProvider`: access token trong memory, tự refresh khi 401 (kể cả khi reload trang), logout khi refresh fail.
- `vite.config.ts`: proxy `/api` → `http://localhost:8000` để dev không vướng CORS/cookie.
- Trang: Library (list + dropzone), Upload status (progress + retry), Reader (PDF + text + support + quiz), Dashboard, Profile, `?debug=1` overlay điểm tín hiệu.

## 10. Phân công workstream (4 người)

| Workstream | Nội dung | Phụ trách | Tải |
|---|---|---|---|
| **A. Nền tảng & Auth** | migration 0002, auth backend, ownership deps, docker/CI, documents API, Library/Upload/Login UI | TV1 | cao |
| **B. Ingest & dữ liệu** | extract/segment/page_no/bbox, difficulty scoring, upload validation, job status API, script F1 | TV2 | cao |
| **C. Thích ứng** | event SDK, scoring hành vi, ngưỡng, popup, quiz logic, dashboard API, đồng bộ trang PDF | TV3 | cao |
| **D. Nội dung & UI học tập** | Gemini + fallback, kiểm tra trích dẫn, quota, Reader/Support/Quiz/Dashboard UI, báo cáo gọn | TV4 | cao |

**Ranh giới tích hợp (chốt):**
- **Reader end-to-end do D sở hữu** (PDF + text + popup + support + quiz UI). C cung cấp event SDK/engine/ngưỡng; B cung cấp đoạn/câu/page/bbox; A cung cấp API/route/auth.
- **Quiz:** C = luật 2 vòng; D = UI. **Dashboard:** C = API tổng hợp; D = UI.
- Mã công việc chi tiết (**A1–A9 / B1–B8 / C1–C8 / D1–D9**), DoD và phụ thuộc: `docs/ASSIGNMENT.md`.

Nguyên tắc: mỗi workstream có một người dẫn, chịu Definition of Done; schema/API contract chốt ở tuần 1 trước khi code song song.

## 11. Lộ trình 6 tuần + tiêu chí nghiệm thu

| Tuần | Việc | Nghiệm thu (bắt buộc) |
|---|---|---|
| **1** | Migration 0002; auth backend + deps; docker/CI; contract API | Đăng ký/đăng nhập/refresh/logout chạy; user A không đọc được dữ liệu user B (404); CI xanh |
| **2** | Upload + ingest (extract/segment/page_no/score) + job status; Library/Upload UI | Upload PDF thật → `queued→processing→ready`; thấy đoạn + điểm khó; PDF scan bị 422 |
| **3** | Sinh nội dung nền + kiểm tra trích dẫn + quota/fallback; Reader + Support panel | Đọc được, tóm tắt/diễn giải có trích dẫn; tắt mạng vẫn có fallback |
| **4** | Event SDK + adaptive engine + popup + quiz 2 vòng | Luồng đọc→popup→hỗ trợ→quiz chạy end-to-end; 1 popup/đoạn |
| **5** | Dashboard/Profile + admin tối giản + hardening + E2E Playwright | Dashboard đủ 4 chỉ số + trạng thái rỗng; rate limit/upload validation có test; E2E xanh |
| **6** | Eval gọn (F1 trên 8 tài liệu có nhãn, usability nhanh 3–5 người), deploy Docker, báo cáo + demo | Số liệu F1 + báo cáo gọn; bản chạy Docker; demo tài liệu thứ 9 chưa gán nhãn |

**Việc làm ngay tuần 1 (thứ tự):**
1. Chốt contract auth + document + event + content (Pydantic).
2. Viết migration 0002 (kèm bảng `contents`) + cập nhật models.
3. Auth endpoints + test ownership.
4. Docker service backend/frontend + volume uploads.
5. Khung UI login/library.

## 12. File thay đổi chính

**Backend**
- `requirements.txt`: `pyjwt`, `argon2-cffi`, `email-validator` (cho `EmailStr`), `python-multipart`, `slowapi`, `pymupdf`, `spacy`, `sumy`, `google-genai`, `scikit-learn`, `rouge-score`, **`torch` (CPU) + `transformers` + `sentencepiece` + `protobuf`** (D-32: DeBERTa đóng băng); **không** cần `textstat`/`wordfreq` — FK/Fog tự viết, AWL bỏ khỏi đường chính.
- **spaCy model**: `en_core_web_sm` cài bằng URL wheel trong Dockerfile (không nằm trong `requirements.txt`), cache layer; ghi rõ biến thể để CI không tải lại mỗi lần.
- `app/config.py`: JWT secret/expiry, upload limits, generation caps, storage root, `JOB_TIMEOUT_MINUTES`.
- `app/models.py`, `alembic/versions/0002_product_auth_upload.py`.
- `app/core/security.py`, `app/core/deps.py`.
- `app/api/`: `auth.py`, `documents.py`, `learning.py` (gộp sessions/events/paragraphs/quizzes/dashboard), `admin.py`, `health.py`.
- `app/schemas/`: `auth.py`, `documents.py`, `learning.py` (event/content/quiz/dashboard nằm trong `learning.py`).
- `app/services/`: `ingest.py`, `extract.py`, `segment.py`, `difficulty.py` (B); `generate.py`, `citations.py` (D); `scoring.py`, `quiz.py`, `dashboard.py` (C).
- `app/main.py`: routers, exception handlers, startup reaper.
- `tests/`: auth, ownership, upload validation, ingest (mock), scoring, citations, dashboard, batch atomicity.
- **Cấu trúc chốt + quyền sở hữu:** `docs/PROJECT_STRUCTURE.md`.

**Frontend**
- `src/api/`: `client.ts`, `auth.ts`, `documents.ts`, `learning.ts`, `contents.ts`.
- `src/auth/AuthProvider.tsx`.
- `src/pages/{Layout,Login,Register,Library,UploadStatus,Reader,Dashboard,Profile}.tsx`.
- `src/components/{UploadDropzone,JobProgress,ReaderPane,SupportPanel,QuizPanel,DashboardCards,SignalOverlay}.tsx`.
- `src/lib/events.ts`.
- `e2e/` (Playwright).

**Hạ tầng**
- `docker-compose.yml`: thêm `backend`, `frontend` (nginx), volume `uploads`.
- `.env.example`: `JWT_SECRET`, `ACCESS_TOKEN_MINUTES`, `REFRESH_TOKEN_DAYS`, `MAX_UPLOAD_MB`, `MAX_PAGES`, `MAX_GENERATION_PARAGRAPHS`, `AI_DAILY_CALL_LIMIT`, `AI_DAILY_PARAGRAPH_LIMIT`, `JOB_TIMEOUT_MINUTES`, `GEMINI_*`, `STORAGE_ROOT`.
- CI (`.github/workflows/ci.yml`): thêm `services: postgres:16` + `DATABASE_URL` cho job backend; test và **migration** chạy trên PostgreSQL (không SQLite), có healthcheck trước khi pytest.

## 13. Kiểm chứng

```bash
cd backend && pytest && ruff check . && black --check .
alembic upgrade head && alembic downgrade -1 && alembic upgrade head
cd frontend && npm run lint && npm run build
npx playwright test
```

Kịch bản bắt buộc:
1. 2 user: A upload, B `GET /documents/{id}` → 404; B `GET /paragraphs/{id}` và `POST /quizzes/{id}/answer` của A → 404.
2. PDF scan → 422; PDF 2 cột → câu đúng thứ tự.
3. Job `queued→processing→ready`; UI thấy tiến trình.
4. Batch có 1 event sai → không event nào được ghi.
5. 2 request đồng thời đổi threshold → không lost-update.
6. Demo tài liệu thứ 9 chưa gán nhãn → vẫn chấm điểm + popup.
7. Tắt mạng → fallback CPU hoạt động; LLM trả JSON hỏng → không ghi content, fallback chạy.
8. Refresh token bị thu hồi → 401; dùng lại token đã rotate → 401 + revoke toàn bộ.
9. Ingest retry giữa chừng → không trùng paragraph, không nổ unique constraint.
10. Upload cùng file 2 lần → lần 2 trả `deduplicated: true`, không thêm job.
11. Upload PDF 100 trang / 400 đoạn → 60 đoạn khó có content ngay, đoạn khác lazy theo quota; API vẫn phản hồi trong lúc job chạy (không block event loop).
12. Xóa document khi job đang `processing` → job chuyển `cancelled`, file mất, không lỗi 500.

## 14. Tài liệu cần cập nhật khi triển khai

- `plan/Ke hoach trien khai chi tiet.md` → thêm banner "đã thay thế bởi plan sản phẩm".
- `docs/DATA_CONTRACT.md`, `docs/schema.md`, `docs/schema.dbml`, `docs/schema.sql` → schema v3.
- `docs/ASSIGNMENT.md` → workstream A–D + **task A1–A9 / B1–B8 / C1–C8 / D1–D9** kèm DoD/trạng thái.
- `docs/BOOTSTRAP_TASKS.md` → **đã viết lại** theo hướng sản phẩm (schema v3, `/api/auth`, batch atomic).
- `docs/CONTRIBUTING.md` → mã branch/PR theo A–D.
- `docs/DECISIONS.md` + `docs/CONTRACTS/` → nhật ký quyết định đã chốt (D-01..D-10) và hợp đồng event/content/api/config; **bổ sung D-11** (refresh token `{id}.{secret}` + SHA-256, reuse detection), **D-12** (dedupe upload theo `(owner_id, sha256)`), **D-13** (sinh content top-60 đoạn + lazy).
- `README.md` → hướng dẫn chạy Docker đầy đủ (db + backend + frontend).

## 15. Ngoài phạm vi

OCR bản scan · thanh toán/gói dịch vụ · chia sẻ tài liệu giữa user · mobile app · deploy HA/autoscale · đánh giá học thuật đầy đủ (kappa 2 người, 5–10 người × 2 phiên) · quên mật khẩu/xác thực email · seed corpus công khai (`docs/DECISIONS.md` D-02, D-03).

## 16. Rủi ro & giảm thiểu

| Rủi ro | Giảm thiểu |
|---|---|
| Trích PDF 2 cột sai thứ tự | detect cột + test 5 PDF mẫu; cảnh báo người dùng khi không chắc |
| Gemini hết quota/chi phí | hạn mức/ngày/user, batch, cache, fallback CPU |
| Mất job khi restart | startup reaper (`JOB_TIMEOUT_MINUTES`) + retry; tách service để đổi Celery sau |
| BackgroundTasks chặn event loop do PyMuPDF/spaCy sync | `run_ingest` sync + threadpool, DB session riêng/job; test API phản hồi khi job chạy |
| Refresh token không tra cứu được nếu hash salted | token `{id}.{secret}`, lưu SHA-256, rotate + reuse detection |
| Ingest retry ghi trùng paragraph | xóa/thay thế theo document trong 1 transaction; test retry |
| Prompt injection từ PDF | vùng dữ liệu tách biệt, system prompt cố định, output schema |
| Rò dữ liệu chéo user | test ownership bắt buộc trong CI; 404 thay vì 403 |
| Upload độc hại/quá lớn | giới hạn size/trang + magic bytes + rate limit |
| Scope phình (auth/upload tốn hơn dự kiến) | cắt theo mục 15; ưu tiên luồng upload→đọc→hỗ trợ trước, admin/OCR sau |

## 17. Trạng thái triển khai (cập nhật 2026-11-10)

> **Đã reset code về baseline HEAD** để chuẩn bị giao việc. Repo chỉ còn khung ban đầu: `GET /api/health` + `models.py`/`0001_initial_schema` (**schema v1 cũ**: `learners`, `difficulty_level`, `sessions.learner_id` — **chưa** migrate v3). **Mọi task A1–A9 / B1–B8 / C1–C8 / D1–D9 bắt đầu ở ⬜** (A1 sẽ chuyển schema sang v3 bằng migration 0002).

- Đã revert code/config: backend (`config/db/models/main`, test cũ), frontend (`App/styles/package`), `docker-compose`, `.env.example`.
- Đã xoá file implementation mới: `api/{auth,documents,learning,admin}`, `core/`, `schemas/`, `services/`, `pages/`, `api/` FE, `auth/` FE, migration `0002`/`0003`.
- Giữ tài liệu kế hoạch/hợp đồng: `docs/`, `plan/`, `README`.
- Backup trước khi revert: `repo-backup-*.zip` (scratchpad phiên).
- Baseline kiểm chứng: backend `pytest` **3 passed** (health + models).

### Đã chốt thêm sau review (2026-11-10)

- Migration mới đặt tên **`0002`**, nối `0001` (không nhảy số); thêm bảng **`contents`** (cache theo đoạn) mà bản trước thiếu.
- Refresh token: client giữ `{id}.{secret}`, DB lưu SHA-256; rotate + reuse detection.
- API documents v1 **chỉ trả tài liệu của mình**; `visibility=public` chưa có endpoint/seed (D-02).
- Ingest: `run_ingest` sync trên threadpool, DB session riêng/job; retry **idempotent**; sinh content top-60 đoạn khó, phần còn lại lazy on-demand.
- Dedupe upload theo `(owner_id, sha256)`; `DELETE` hủy job + unlink file.
- Same-origin qua Vite proxy (dev) / nginx (prod) để cookie `SameSite=Lax` hoạt động.
- Rate limit lấy IP từ `X-Forwarded-For`; CI chạy PostgreSQL service.
- Quiz 2 vòng: đặc tả trigger, so khớp đáp án, unique `(session, paragraph, round)`.
- Kịch bản kiểm chứng mở rộng 8 → 12 case (§13).

### Chưa implement
- **Toàn bộ A1–A9 / B1–B8 / C1–C8 / D1–D9** — xem `docs/ASSIGNMENT.md`.

### Sub-plan riêng: xác định "thế nào là khó đọc" (2026-11-13)

- Tách **B6 + B8** thành plan riêng, tự chứa: **`plan/difficulty-subsystem.md`**.
- Đã đo thật trên 8 PDF trong `data/raw/` (292 đoạn, 8 trang đầu/tài liệu): trung vị **70 từ/đoạn**, **23% đoạn < 40 từ**, chấm điểm **4.4 ms/đoạn** (≈1.76 s cho 400 đoạn).
- Phát hiện then chốt: chuẩn hoá min–max **theo từng tài liệu** luôn ép đúng 1/3 đoạn thành "khó" (doc04 dễ vẫn 10/28 khó) → **bác bỏ**; chuyển sang thang tuyệt đối cố định học từ train, đã kiểm khái quát hoá trên 2 tài liệu held-out.
- Chốt thêm **D-14…D-18** (`docs/DECISIONS.md`): bounds tuyệt đối, ngưỡng bằng grid search trên nhãn người, co ngót cho đoạn ngắn, mẫu 400 đoạn/2 người, nghiệm thu macro-F1 ≥ 0.65 + CI.
- **Đã thử model pretrained thật** trên 292 đoạn: `agentlans/deberta-v3-xsmall-readability-v2` (train có ArXiv abstracts). xsmall ≈ base (r=0.986) nhưng nhanh 2.6×. Model ↔ công thức nhóm chỉ **r=0.690**; model chủ yếu học lại Flesch-Kincaid (r=0.916).
- **Kiểm chứng trên benchmark có nhãn người (OneStopEnglish, 567 văn bản 3 mức, split theo bài): KHÔNG ĐẠT.** DeBERTa-xsmall macro-F1 **0.587**, Gunning Fog **0.585**, FK 0.562 — đều **dưới ngưỡng 0.65** của D-05. Chỉ **16.4%** bài có thứ tự E<M<A đúng trên cùng nội dung → model phản ứng với chủ đề bề mặt, không với độ phức tạp do người viết kiểm soát. Dataset train của model có nhãn là **trung bình 6 công thức**, không phải nhãn người.
- Vì vậy **D-20/D-25 đảo ngược**: model zero-shot của bên thứ ba không dùng làm điểm chính (chỉ đối chứng), vì nhãn train của nó là trung bình 6 công thức.
- **✅ CHỐT (D-23):** `microsoft/deberta-v3-xsmall` **đóng băng** (mean-pool 384 chiều) **+ 6 đặc trưng bề mặt** → **Logistic Regression 3 lớp** train trên 400 nhãn người. Đo trên OneStopEnglish, 10 lần chia theo bài: **0.932 ± 0.013** (embedding+LR), **0.945 ± 0.015** (+đặc trưng bề mặt), **10/10 split vượt 0.65**; chỉ 250 mẫu vẫn 0.927. Đối chứng: zero-shot 0.587, Fog 0.585, đoán bừa 0.172 → chênh 0.587→0.932 chứng minh giá trị nằm ở **nhãn người**, không ở kiến trúc.
- **D-24** ghi rõ rủi ro chuyển domain: 0.945 là trên bài báo viết lại cùng nội dung; kỳ vọng trên PDF học thuật thật là **0.75–0.85**; bắt buộc đo lại và báo cáo cả hai.
- **Q1 ĐÃ CHỐT = (b):** bổ sung **tài liệu dễ hơn** (Simple English Wikipedia / VOA Learning English / báo phổ thông) vào tập huấn luyện, giữ arXiv cho lớp khó; mục tiêu ≥130 đoạn/mức; **kiểm soát biến chủ đề** (lấy cùng chủ đề khoa học) để tránh model học "chủ đề" thay vì "độ khó" — thêm task **B8.0**. Kỳ vọng F1 trên dữ liệu thật khi đó: **0.75–0.85** (D-24).
- **Q2 đang lẫn — đã làm rõ:** "khó" có **3 nghĩa** (A khó đọc bề mặt / B khó hiểu do kiến thức nền / C khó hiểu khi đang đọc). Slice này **chỉ làm A**; B **không đo được**; C thuộc C3/C4. Sản phẩm hiển thị = **A ⊕ C**. Rubric cũ viết "nỗ lực đọc hiểu" gây lẫn A với B — đã sửa thành "nỗ lực đọc câu chữ". **Cần nhóm xác nhận chọn A** (D-27).
- **Q3 chưa chốt:** có chấp nhận **+1.1 GB** image (torch cài 483 MB, site-packages 856 MB, weights ~280 MB) không. Không chấp nhận → dùng fallback bề mặt + LR (0.741, vẫn vượt 0.65).
- **D-17 đã sửa:** 400 nhãn giờ **phân tầng theo mức** (~133×3) thay vì "50 đoạn × 8 tài liệu", vì corpus có thêm tài liệu dễ.
- **Chưa viết code** — slice ở trạng thái ⬜. Tổng **~12.5 ngày công** (14.5 person-days) sau khi thêm B8.0.

### Tài liệu phân công đã đồng bộ (2026-11-10)

- `docs/ASSIGNMENT.md`: workstream A–D + task **A1–A9 / B1–B8 / C1–C8 / D1–D9** kèm DoD, tuần, trạng thái (tất cả ⬜).
- `docs/SHARED_LOCKED.md`: điểm chung đã chốt (quyết định, hợp đồng, ranh giới, nguyên tắc, trạng thái code).
- `docs/CONTRIBUTING.md`: mã branch/commit/PR theo A–D.
- `docs/PROJECT_STRUCTURE.md`: cấu trúc file + quyền sở hữu (khớp §12).
- `docs/BOOTSTRAP_TASKS.md`: viết lại theo sản phẩm (schema v3, `/api/auth`, batch **atomic**); bản cũ theo WP1–WP11/`learners` đã bỏ.
- Đã thống nhất: giới hạn `MAX_PAGES`=100 (vượt → 422), scan/mã hóa bị từ chối **đồng bộ ở upload**; Reader end-to-end do D sở hữu.
- Đã chốt quyết định sản phẩm tại `docs/DECISIONS.md` (D-01..D-10); hợp đồng kỹ thuật tại `docs/CONTRACTS/` (event/content/api/config). Quota Gemini = 25 batch (≈200 đoạn)/ngày/user; MVP không seed corpus công khai.
