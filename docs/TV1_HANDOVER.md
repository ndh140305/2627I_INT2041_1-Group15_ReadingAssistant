# Bàn giao TV1 - Nền tảng và Auth

Cập nhật: 2026-12-15

## 0. Hướng dẫn chạy thử

### A. Chạy toàn bộ bằng Docker Compose

Yêu cầu: Docker Desktop đang bật.

```bash
# Từ thư mục gốc repository
docker compose up -d db
docker compose up -d --build backend frontend
```

Kiểm tra dịch vụ:

```bash
docker compose ps
curl.exe -fsS http://localhost:8000/api/health
curl.exe -fsS -o NUL -w "%{http_code}" http://localhost:5173/login
```

Kết quả mong đợi:

- Backend health: `{"status":"ok"}`
- Frontend `/login`: HTTP `200`
- API Swagger: `http://localhost:8000/docs`
- Web app: `http://localhost:5173`

Xem log khi lỗi:

```bash
docker compose logs -f db
docker compose logs -f backend
docker compose logs -f frontend
```

Dừng toàn bộ:

```bash
docker compose down
```

Giữ volume PostgreSQL và uploads:

```bash
docker compose down
```

Xóa cả volume database/uploads nếu muốn reset dữ liệu:

```bash
docker compose down -v
```

### B. Chạy backend và frontend riêng trong môi trường local

#### 1. Khởi động PostgreSQL

```bash
docker compose up -d db
```

#### 2. Chạy migration và backend

```bash
cd backend
python -m venv .venv

# Windows PowerShell
.venv\Scripts\Activate.ps1

pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000 --proxy-headers --forwarded-allow-ips=*
```

Backend chạy tại `http://localhost:8000`.

#### 3. Chạy frontend

Mở terminal khác:

```bash
cd frontend
npm install
npm run dev
```

Frontend chạy tại `http://localhost:5173` và proxy `/api` sang backend.

### C. Tạo tài khoản và đăng nhập

Mở `http://localhost:5173/register`, nhập:

- Email hợp lệ.
- Mật khẩu tối thiểu 8 ký tự.
- Tên hiển thị là tùy chọn.

Sau đăng ký thành công, hệ thống đăng nhập và chuyển sang `/library`.
Đăng nhập lại có thể kiểm tra tại `http://localhost:5173/login`.

Khi reload trang `/library`, hệ thống sẽ dùng refresh cookie để xin access token mới.
Access token không lưu trong `localStorage`.

### D. Kiểm tra auth bằng API/cURL

PowerShell:

```powershell
$base = "http://localhost:8000"

$register = @{
  email = "tv1-test@example.com"
  password = "password123"
  display_name = "TV1 Test"
} | ConvertTo-Json

Invoke-RestMethod -Method Post -Uri "$base/api/auth/register" `
  -ContentType "application/json" -Body $register

$login = @{
  email = "tv1-test@example.com"
  password = "password123"
} | ConvertTo-Json

$response = Invoke-RestMethod -Method Post -Uri "$base/api/auth/login" `
  -ContentType "application/json" -Body $login

$response.access_token
```

Lưu access token trong PowerShell:

```powershell
$headers = @{ Authorization = "Bearer $($response.access_token)" }
Invoke-RestMethod -Method Get -Uri "$base/api/auth/me" -Headers $headers
```

Refresh cookie cần giữ cookie jar; cURL thông thường:

```bash
curl.exe -c cookies.txt -H "Content-Type: application/json" ^
  -d "{\"email\":\"tv1-test@example.com\",\"password\":\"password123\"}" ^
  http://localhost:8000/api/auth/login

curl.exe -b cookies.txt -X POST http://localhost:8000/api/auth/refresh
curl.exe -b cookies.txt -X POST http://localhost:8000/api/auth/logout
```

### E. Kiểm tra upload

Tại frontend:

1. Đăng nhập.
2. Mở `/library`.
3. Chọn hoặc kéo thả một PDF có text layer.
4. Nhập tiêu đề tùy chọn.
5. Nhấn **Tải lên**.
6. Màn hình chuyển sang `/documents/:id/status`.

PDF hiện không có xử lý ingest thực tế:

- Upload tạo `documents` và `ingest_jobs`.
- Job mới có trạng thái `queued`.
- TV2 phải triển khai `run_ingest(job_id)` để chuyển sang `processing/ready/failed`.

Kiểm tra PDF bằng API sau khi đăng nhập:

```powershell
curl.exe -X POST "http://localhost:8000/api/documents" ^
  -H "Authorization: Bearer <ACCESS_TOKEN>" ^
  -F "file=@C:\duong-dan\test.pdf" ^
  -F "title=Test document"
```

Các trường hợp upload cần test:

- File không phải PDF: HTTP `422`.
- File không có text layer/scan/encrypted: HTTP `422`.
- File lớn hơn `MAX_UPLOAD_MB`: HTTP `413`.
- PDF trên `MAX_PAGES`: HTTP `422`.
- Upload trùng cùng owner/SHA-256: trả lại document/job hiện có, không tạo job mới.

### F. Chạy test tự động

Backend:

```bash
cd backend
pytest
ruff check .
black --check .
```

Migration PostgreSQL thực:

```bash
docker compose up -d db
cd backend
alembic upgrade head
alembic downgrade -1
alembic upgrade head
```

Frontend:

```bash
cd frontend
npm test
npm run lint
npm run build
```

Playwright:

```bash
cd frontend
npx playwright install chromium
npm run test:e2e
```

Lưu ý: Playwright hiện chủ yếu kiểm tra protected route và trang auth/register.
Luồng Reader/quiz/dashboard chưa thể chạy vì TV3/TV4 chưa triển khai.

## 1. Trạng thái tổng thể

**Đánh giá: PARTIAL**

TV1 đã hoàn thành phần nền tảng database, auth, documents API, Docker/CI và frontend foundation.
Các luồng Reader, quiz và dashboard thuộc workstream C/D vẫn chưa có trong repository, vì vậy không thể nghiệm thu đầy đủ A9.

## 2. Kết quả theo task

| Task | Trạng thái | Đã hoàn thành | Còn thiếu hoặc cần xác minh |
|---|---|---|---|
| A1 - Migration/schema | DONE | Migration `0002_product_auth_upload.py`; models v3; upgrade/downgrade/re-upgrade trên PostgreSQL | Không còn dùng SQLite cho migration test |
| A2 - Auth API | DONE | Register, login, refresh rotation, logout, me, Argon2, JWT HS256 | Cần bổ sung test độc lập cho access token hết hạn và reuse khi restart |
| A3 - Ownership/Admin | DONE | `get_current_user`, `require_admin`, owned document/session dependency, 404 ownership | Cần test admin 403 và session ownership đầy đủ |
| A4 - Documents API | PARTIAL | Upload/list/get/delete/status/paragraphs, dedupe theo `(owner_id, sha256)` | Chưa có `run_ingest` thực tế; upload chỉ tạo job, chưa chuyển job sang xử lý. Giao phần PDF/ingest cho TV2 |
| A5 - Docker/CI | DONE | PostgreSQL, backend, frontend nginx, volume uploads, CI PostgreSQL | Chưa có bằng chứng CI GitHub thực tế; đã kiểm chứng Docker compose local |
| A6 - UI foundation | DONE | AuthProvider, login/register/library/upload-status, protected route, TanStack Query, memory access token | Chưa có route Reader/Dashboard của TV4 |
| A7 - Rate limit | PARTIAL | Login 5/phút/IP và upload 10/giờ/user bằng giới hạn in-process | Chưa có test riêng và cơ chế phân phối ngoài nhiều instance chưa được cấu hình |
| A8 - Audit/security | DONE | Log auth register/login/refresh/logout/reuse; không trả password_hash/token_hash | Cần test mở rộng để che dữ liệu nhạy cảm trong mọi response |
| A9 - E2E | PARTIAL | Playwright config/spec auth + protected route; 1 spec chạy pass | Chưa có luồng login → upload → Reader → quiz → dashboard do C/D chưa triển khai |

## 3. Phần đã triển khai

### Database

- Migration: `backend/alembic/versions/0002_product_auth_upload.py`
- Revision: `0002_product_auth_upload`
- Down revision: `0001_initial_schema`
- SQLAlchemy models: `backend/app/models.py`
- Bảng chính: `users`, `refresh_tokens`, `ingest_jobs`
- Dữ liệu ownership: `documents.owner_id`, `documents.visibility`, `documents.status`
- Session: `sessions.user_id`, `session_no`, `updated_at`
- Paragraph: `page_no`, `bbox`, `intrinsic_level`

### Authentication

- Mã hóa password bằng Argon2.
- Access JWT HS256, 15 phút.
- Refresh token 7 ngày theo định dạng `{id}.{secret}`.
- Database chỉ lưu SHA-256 của secret.
- Refresh cookie HTTP-only, Secure theo cấu hình, SameSite=Lax, Path=/api/auth.
- Access token chỉ lưu trong memory frontend.
- Refresh rotation và reuse detection.

### Documents

- `POST /api/documents`
- `GET /api/documents`
- `GET /api/documents/{id}`
- `DELETE /api/documents/{id}`
- `GET /api/documents/{id}/status`
- `GET /api/documents/{id}/paragraphs`
- Magic bytes PDF, giới hạn kích thước, số trang và text layer.
- File lưu theo `STORAGE_ROOT/{user_id}/{document_id}.pdf`.
- Dedupe trong phạm vi cùng owner và SHA-256.

### Frontend

- React Router.
- TanStack Query.
- React Hook Form và Zod.
- AuthProvider.
- Login/Register/Library/UploadStatus.
- Protected route `/library` và `/documents/:id/status`.
- Access token refresh khi reload hoặc gặp 401.

### Infrastructure

- `docker-compose.yml`: db/backend/frontend.
- `backend/Dockerfile`.
- `frontend/Dockerfile` và nginx proxy `/api`.
- Upload volume `uploads`.
- CI backend với PostgreSQL service.
- CI frontend build/lint/E2E foundation.

## 4. Phần chưa hoàn thiện

### A4 - xử lý ingest

- Chưa có service chạy thật sau upload.
- Job được tạo ở trạng thái `queued` nhưng chưa được chuyển sang `processing/ready/failed`.
- Không có `run_ingest(job_id)` thực tế.
- Chờ TV2 triển khai B1–B7 và cập nhật job contract.

### A7 - kiểm thử rate limit

- Chưa có test xác minh 429 sau đúng số lần giới hạn.
- Giới hạn hiện nằm trong process memory; nhiều backend instance sẽ không chia sẻ counter.
- Khi deploy nhiều replica cần chuyển sang Redis/store đồng bộ hoặc cơ chế khác đã thống nhất.

### A9 - E2E toàn luồng

- Chưa có trang Reader.
- Chưa có API/UI quiz.
- Chưa có Dashboard API/UI.
- Chưa thể chạy spec: login → upload → đọc → quiz → dashboard.
- Chỉ có Playwright auth/protected-route foundation.

### Phần còn chờ workstream khác

- TV2: PDF extract, segment, page/bbox, intrinsic difficulty, ingest job stage/progress/retry.
- TV3: sessions/events, scoring, quiz API và dashboard API.
- TV4: Reader, Support Panel, Quiz UI, Dashboard/Profile UI.

## 5. Kết quả kiểm thử đã chạy

| Kiểm tra | Kết quả |
|---|---|
| PostgreSQL migration clean upgrade | PASS |
| `alembic downgrade -1` | PASS |
| `alembic upgrade head` sau downgrade | PASS |
| Backend pytest | 6 passed |
| Backend Ruff | PASS |
| Backend Black check | PASS |
| Frontend Vitest | 1 passed |
| Frontend ESLint | PASS |
| Frontend production build | PASS |
| Playwright | 1 passed |
| Docker backend `/api/health` | `{"status":"ok"}` |
| Docker frontend `/login` | HTTP 200 |

## 9. Lỗi đã phát hiện và cách sửa

### 500 tại `GET /api/documents/{id}/status`

Triệu chứng:

- Backend trả `ValidationError: 1 validation error for JobStatusOut`.
- Pydantic nhận `IngestJob` nhưng `JobStatusOut` chưa bật `from_attributes`.

Cách sửa:

- Thêm `model_config = {"from_attributes": True}` cho `JobStatusOut`.
- Thêm cùng cấu hình cho `ParagraphOut` để tránh lỗi ORM tương tự ở endpoint paragraphs.
- Thêm test `test_document_status_from_job`.

Kết quả xác minh:

- Backend test: `test_document_status_from_job` PASS.
- Docker: upload PDF tạo document/job.
- Docker: `GET /api/documents/{document_id}/status` trả HTTP 200:

```json
{
  "id": "88f6c3a0-1f65-4db4-83ac-28c53230687c",
  "status": "queued",
  "stage": "queued",
  "progress": 0,
  "error": null,
  "attempts": 0
}
```

Lệnh kiểm tra chính:

```bash
cd backend
pytest
ruff check .
black --check .
alembic upgrade head
alembic downgrade -1
alembic upgrade head

cd ../frontend
npm test
npm run lint
npm run build
npm run test:e2e
```

## 6. Các vấn đề cần người nhận biết

1. A4 chưa hoàn thành vòng ingest thực tế.
2. A7 chưa có test 429 và chưa có distributed rate limit.
3. A9 chỉ mới là foundation, chưa phải full user flow.
4. Cần TV2 cung cấp đoạn/câu/page/bbox theo contract để Reader hoạt động.
5. Cần TV3 cung cấp sessions/events/quiz/dashboard API.
6. Cần TV4 cung cấp Reader/Support/Quiz/Dashboard UI.
7. CI GitHub chưa thể xác nhận chạy qua một PR thực tế.

## 7. File bàn giao chính

- Database: `backend/app/models.py`
- Migration: `backend/alembic/versions/0002_product_auth_upload.py`
- Security: `backend/app/core/security.py`
- Dependencies: `backend/app/core/deps.py`
- Auth: `backend/app/api/auth.py`, `backend/app/schemas/auth.py`
- Documents: `backend/app/api/documents.py`, `backend/app/schemas/documents.py`
- Admin: `backend/app/api/admin.py`
- Frontend auth: `frontend/src/auth/AuthProvider.tsx`
- API client: `frontend/src/api/client.ts`
- Auth API: `frontend/src/api/auth.ts`
- Documents API: `frontend/src/api/documents.ts`
- UI: `frontend/src/pages/`, `frontend/src/components/`
- Docker: `docker-compose.yml`, `backend/Dockerfile`, `frontend/Dockerfile`
- CI: `.github/workflows/ci.yml`
- Test: `backend/tests/test_auth.py`, `frontend/e2e/auth-library.spec.ts`

## 8. Xác nhận Definition of Done

- A1: đạt.
- A2: đạt phần backend/core; cần test bổ sung access expiry.
- A3: đạt phần dependency; cần test admin và session ownership đầy đủ.
- A4: PARTIAL do ingest thuộc TV2.
- A5: đạt local Docker; CI cần được xác nhận qua GitHub Actions.
- A6: đạt foundation.
- A7: PARTIAL do thiếu test và distributed setup.
- A8: đạt phần implementation; test nhạy cảm cần bổ sung.
- A9: PARTIAL do thiếu luồng C/D.
