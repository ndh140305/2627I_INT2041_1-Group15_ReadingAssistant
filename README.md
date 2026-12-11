# Trợ lý đọc hiểu tài liệu học thuật tiếng Anh — Nhóm 15

Ứng dụng web hỗ trợ sinh viên đọc hiểu tài liệu học thuật tiếng Anh: phát hiện đoạn khó bằng tín hiệu hành vi, gợi ý tóm tắt/giải thích có trích dẫn, kiểm tra mức độ hiểu và dashboard tiến độ.

> **Trạng thái TV1:** migration/auth/ownership/documents/Docker/CI/UI nền tảng đã triển khai. Reader, quiz và dashboard API/UI thuộc TV3/TV4 vẫn chờ task tương ứng.

## Cấu trúc repo

```
backend/        FastAPI + SQLAlchemy + Alembic (PostgreSQL) — khung ban đầu
frontend/       React + TypeScript + Vite — khung ban đầu
docs/           Quy ước, phân công, hợp đồng, khung báo cáo
data/           Kho tài liệu nguồn (data/raw/) + metadata (data/sources.md)
docker-compose.yml   (hiện chỉ có service PostgreSQL)
```

## Yêu cầu

- Python 3.10+
- Node 20+
- Docker + Docker Compose

## Chạy nhanh (baseline hiện tại)

1) Cấu hình môi trường:

```bash
cp .env.example .env
# .env.example hiện chỉ chứa cấu hình PostgreSQL + CORS.
# Các biến JWT_*, GEMINI_*, MAX_UPLOAD_MB... sẽ được thêm ở task A1/A5.
```

2) Khởi động PostgreSQL:

```bash
docker compose up -d db
```

3) Backend:

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate    |  Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

4) Frontend (terminal khác):

```bash
cd frontend
npm install
npm run dev
```

- Web dev: http://localhost:5173
- API health: http://localhost:8000/api/health
- Swagger: http://localhost:8000/docs

## API hiện có

- `GET /api/health` → `{"status": "ok"}`.
- `GET /` → thông tin API.
- `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/refresh`, `POST /api/auth/logout`, `GET /api/auth/me`.
- `POST/GET /api/documents`, `GET/DELETE /api/documents/{id}`, `GET /api/documents/{id}/status`, `GET /api/documents/{id}/paragraphs`.

Các endpoint learning và luồng đọc/quiz/dashboard thuộc workstream B/C/D. Auth và documents thuộc TV1 đã triển khai trong phạm vi A1–A8.

## Kiểm thử & lint

```bash
# Backend
cd backend && pytest && ruff check . && black --check .

# Frontend
cd frontend && npm run lint && npm run build
```

## Tài liệu

- `docs/CONTRIBUTING.md` — quy ước nhánh/commit/PR
- `docs/BOOTSTRAP_TASKS.md` — hợp đồng còn lại (event/content/API) theo hướng sản phẩm
- `docs/DATA_CONTRACT.md` — hợp đồng schema DB v3 (đích), ràng buộc ACID, quy ước id
- `docs/CONTRACTS/` — hợp đồng đã chốt: event, content/quiz, API v1, config
- `docs/DECISIONS.md` — nhật ký quyết định (quota, corpus, privacy, eval...)
- `docs/schema.md` — ERD (Mermaid) + mô tả từng bảng (schema v3 đích)
- `docs/schema.dbml` — sơ đồ cho dbdiagram.io (schema v3 đích)
- `docs/schema.sql` — DDL PostgreSQL của schema v3 (đích; `models.py` hiện vẫn là v1)
- `docs/ASSIGNMENT.md` — phân công thành viên (workstream A–D) + đặc tả UI
- `docs/PROJECT_STRUCTURE.md` — cấu trúc file & quyền sở hữu (chốt trước khi code song song)
- `docs/SHARED_LOCKED.md` — điểm chung đã chốt (quyết định, hợp đồng, ranh giới, nguyên tắc)
- `docs/EXPERIMENT_LOG_TEMPLATE.md` — mẫu biên bản thí nghiệm
- `plan/product-web-app.md` — kế hoạch hiện hành (web sản phẩm)
- `plan/Ke hoach trien khai chi tiet.md` — kế hoạch đồ án cũ (tham chiếu)
- `data/sources.md` — kho tài liệu nguồn
