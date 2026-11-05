# Trợ lý đọc hiểu tài liệu học thuật tiếng Anh — Nhóm 15

Ứng dụng web hỗ trợ sinh viên đọc hiểu tài liệu học thuật tiếng Anh: phát hiện đoạn khó bằng tín hiệu hành vi, gợi ý tóm tắt/giải thích có trích dẫn, kiểm tra mức độ hiểu và dashboard tiến độ.

## Cấu trúc repo

```
backend/        FastAPI + SQLAlchemy + Alembic (PostgreSQL)
frontend/       React + TypeScript + Vite
docs/           Quy ước, phân công, khung báo cáo, mẫu biên bản
data/           Kho tài liệu nguồn (data/raw/) + metadata (data/sources.md)
docker-compose.yml
```

## Yêu cầu

- Python 3.10+
- Node 20+
- Docker + Docker Compose

## Chạy nhanh

1) Cấu hình môi trường:

```bash
cp .env.example .env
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

- API: http://localhost:8000/api/health
- Swagger: http://localhost:8000/docs
- Web: http://localhost:5173

## Kiểm thử & lint

```bash
# Backend
cd backend && pytest && ruff check . && black --check .

# Frontend
cd frontend && npm run lint && npm run build
```

## Tài liệu

- `docs/CONTRIBUTING.md` — quy ước nhánh/commit/PR
- `docs/ASSIGNMENT.md` — phân công thành viên
- `docs/REPORT_OUTLINE.md` — khung báo cáo
- `docs/EXPERIMENT_LOG_TEMPLATE.md` — mẫu biên bản thí nghiệm
- `Ke hoach trien khai chi tiet.md` — kế hoạch triển khai
- `data/sources.md` — kho tài liệu nguồn
