# Hướng dẫn chạy app tại local

Hướng dẫn này áp dụng cho **trạng thái baseline hiện tại** của repo: backend FastAPI
(chỉ có `/api/health`) + PostgreSQL qua Docker + frontend React/Vite.

## 0. Yêu cầu môi trường

| Thành phần | Phiên bản | Kiểm tra |
|---|---|---|
| Python | 3.10+ | `python --version` |
| Node.js | 20+ | `node --version` |
| Docker Desktop | đang chạy | `docker version` |
| Docker Compose | v2 (`docker compose`) | `docker compose version` |

> Windows: dùng PowerShell. Nếu `python` không có, thử `py -3`.

Cấu trúc cổng mặc định:

| Service | Cổng | URL |
|---|---|---|
| Frontend (Vite dev) | 5173 | http://localhost:5173 |
| Backend (uvicorn) | 8000 | http://localhost:8000 |
| PostgreSQL | 5432 | `localhost:5432` |

---

## 1. Cấu hình biến môi trường

Từ **thư mục gốc repo**:

```powershell
Copy-Item .env.example .env
```

File `.env` mặc định:

```env
POSTGRES_DB=reading_assistant
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres
POSTGRES_PORT=5432
DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/reading_assistant
CORS_ORIGINS=["http://localhost:5173"]
```

Backend đọc cấu hình qua `pydantic-settings` với `env_file=".env"`, nên file `.env`
phải nằm ở **thư mục làm việc khi chạy uvicorn** — tức `backend/`. Tạo thêm bản trong
backend nếu chạy từ đó:

```powershell
Copy-Item .env.example backend\.env
```

> `.env` đã nằm trong `.gitignore` — không commit.

---

## 2. Khởi động PostgreSQL

```powershell
docker compose up -d db
docker compose ps          # đợi trạng thái healthy
```

Khi cần xoá sạch dữ liệu (reset DB):

```powershell
docker compose down -v     # CẢNH BÁO: xoá volume pgdata
docker compose up -d db
```

---

## 3. Backend (FastAPI)

```powershell
cd backend

# Tạo virtualenv (bỏ qua nếu đã có .venv)
python -m venv .venv

# Kích hoạt
.\.venv\Scripts\Activate.ps1
# Nếu bị chặn do ExecutionPolicy:
#   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass

# Cài dependency
pip install -r requirements.txt

# Chạy migration (tạo bảng từ alembic/versions/0001_initial_schema.py)
alembic upgrade head

# Chạy server
uvicorn app.main:app --reload --port 8000
```

Kiểm tra:

- Health: http://localhost:8000/api/health → `{"status": "ok"}`
- Swagger UI: http://localhost:8000/docs

> **Lưu ý:** `alembic/env.py` lấy `DATABASE_URL` từ `Settings` (đọc `.env` trong
> `backend/`), không phải `sqlalchemy.url` trong `alembic.ini`. Đảm bảo `backend\.env`
> tồn tại hoặc export biến `DATABASE_URL` trước khi chạy migration.

### Chạy test & lint backend

```powershell
pytest
ruff check .
black --check .
```

---

## 4. Frontend (React + Vite)

Mở **terminal mới**, từ thư mục gốc:

```powershell
cd frontend
npm install
npm run dev
```

Mở http://localhost:5173

Vite đã cấu hình proxy `/api` → `http://localhost:8000`, nên gọi
`fetch('/api/health')` từ frontend sẽ tự chuyển tới backend.

### Kiểm tra build & lint frontend

```powershell
npm run lint
npm run build      # tsc --noEmit + vite build → frontend/dist
npm run preview    # chạy thử bản build tại http://localhost:4173
```

---

## 5. Chạy toàn bộ trong một lần (tóm tắt)

```powershell
# Terminal 1 — DB
docker compose up -d db

# Terminal 2 — Backend
cd backend
.\.venv\Scripts\Activate.ps1
alembic upgrade head
uvicorn app.main:app --reload --port 8000

# Terminal 3 — Frontend
cd frontend
npm run dev
```

---

## 6. Xử lý sự cố thường gặp

| Triệu chứng | Nguyên nhân & cách xử lý |
|---|---|
| `port is already allocated` khi `docker compose up` | Cổng 5432 bị chiếm. Đổi `POSTGRES_PORT` trong `.env` (vd `5433`), cập nhật `DATABASE_URL` tương ứng. |
| `connection refused` khi backend gọi DB | PostgreSQL chưa sẵn sàng. `docker compose ps` và đợi `healthy`. |
| `ModuleNotFoundError: app` khi chạy uvicorn | Chạy uvicorn **trong** `backend/`, không phải thư mục gốc. |
| `alembic` lỗi kết nối DB | Thiếu `backend\.env` hoặc sai `DATABASE_URL`. Kiểm tra mật khẩu/port khớp docker-compose. |
| CORS error trên trình duyệt | `CORS_ORIGINS` phải chứa đúng origin frontend (`http://localhost:5173`). |
| `Activate.ps1 cannot be loaded` | Chạy `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` rồi kích hoạt lại. |
| Frontend gọi `/api` trả 404/502 | Backend chưa chạy ở cổng 8000 hoặc proxy sai trong `vite.config.ts`. |

---

## 7. Dừng mọi thứ

```powershell
# Dừng backend/frontend: Ctrl+C ở từng terminal

# Dừng database (giữ dữ liệu)
docker compose stop db

# Dừng và xoá container (giữ volume)
docker compose down
```

> Các endpoint auth/documents/learning và luồng upload PDF chưa được implement ở
> baseline này (xem `docs/ASSIGNMENT.md`). Khi các task A/B/C/D hoàn thành, cập nhật
> hướng dẫn nếu có thêm biến môi trường (`JWT_*`, `GEMINI_*`, `MAX_UPLOAD_MB`...).
