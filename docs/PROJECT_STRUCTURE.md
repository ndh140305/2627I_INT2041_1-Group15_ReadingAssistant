# Cấu trúc file & quyền sở hữu — LOCKED (2026-11-10)

> Chốt trước khi code song song. Ai muốn tạo/đổi tên/di chuyển file **ngoài vùng của mình** phải báo nhóm + PR vào file này.
> Ký hiệu: ✅ đã có · ⬜ sẽ tạo khi nhận task. Owner ghi theo workstream (A=TV1, B=TV2, C=TV3, D=TV4).
>
> **Trạng thái ✅ phản ánh code tại baseline 2026-11-10 (sau reset §17):** chỉ tồn tại khung health + `models.py`/migration `0001` (schema v1 cũ, chưa phải v3); mọi file khác của A1–D9 vẫn ⬜.
> Lưu ý: `models.py` + `0001_initial_schema` hiện là **schema v1** (`learners`, `difficulty_level`, `sessions.learner_id`), **chưa** khớp `docs/DATA_CONTRACT.md` (v3); việc chuyển sang v3 là task **A1**.

## Quy tắc

1. Mỗi người chỉ tạo/sửa file trong **vùng của workstream mình**; sửa file dùng chung phải PR nhỏ + owner review.
2. **Tên file/thư mục đã chốt** — không tự đổi.
3. **Tạo sẵn thư mục, KHÔNG tạo hàng loạt file rỗng** (tránh lint/test fail). File tạo khi bắt đầu task tương ứng.
4. Backend **giữ `documents.py` + `learning.py`** (đang chạy) — **không tách** `sessions/paragraphs/quizzes/dashboard` để tránh conflict. Plan §12 đã được cập nhật khớp cấu trúc này.
5. Thêm schema mới (event/content/quiz/dashboard) đặt trong `schemas/learning.py` (A giữ), thay đổi qua PR nhỏ.

## Backend

```
backend/
├─ app/
│  ├─ main.py                    ✅ A
│  ├─ config.py                  ✅ A
│  ├─ db.py                      ✅ A
│  ├─ models.py                  ✅ A
│  ├─ api/
│  │  ├─ auth.py                 ⬜ A
│  │  ├─ documents.py            ⬜ A
│  │  ├─ learning.py             ⬜ A (C/D thêm endpoint qua PR)
│  │  ├─ admin.py                ⬜ A
│  │  └─ health.py               ✅ A
│  ├─ core/
│  │  ├─ security.py             ⬜ A
│  │  └─ deps.py                 ⬜ A
│  ├─ schemas/
│  │  ├─ auth.py                 ⬜ A
│  │  ├─ documents.py            ⬜ A
│  │  └─ learning.py             ⬜ A (shared)
│  └─ services/
│     ├─ ingest.py               ⬜ B
│     ├─ extract.py              ⬜ B
│     ├─ segment.py              ⬜ B
│     ├─ difficulty.py           ⬜ B
│     ├─ generate.py             ⬜ D
│     ├─ citations.py            ⬜ D
│     ├─ scoring.py              ⬜ C
│     ├─ quiz.py                 ⬜ C
│     └─ dashboard.py            ⬜ C
├─ alembic/versions/             ✅ A
└─ tests/
   ├─ conftest.py, helpers.py    ⬜ A
   ├─ test_auth.py               ⬜ A
   ├─ test_documents.py          ⬜ A
   ├─ test_health.py             ✅ A
   ├─ test_models.py             ✅ A
   ├─ test_ingest.py             ⬜ B
   ├─ test_scoring.py            ⬜ C
   ├─ test_citations.py          ⬜ D
   └─ test_dashboard.py          ⬜ C
```

## Frontend

```
frontend/
├─ e2e/                          ⬜ A  (Playwright)
└─ src/
   ├─ App.tsx                    ✅ A
   ├─ main.tsx                   ✅ A
   ├─ styles.css                 ✅ A
   ├─ api/
   │  ├─ client.ts               ⬜ A
   │  ├─ auth.ts                 ⬜ A
   │  ├─ documents.ts            ⬜ A
   │  ├─ learning.ts             ⬜ A  (sessions/events/quiz/dashboard)
   │  └─ contents.ts             ⬜ D
   ├─ auth/
   │  └─ AuthProvider.tsx        ⬜ A
   ├─ lib/
   │  └─ events.ts               ⬜ C  (event SDK)
   ├─ pages/
   │  ├─ Layout.tsx              ⬜ A
   │  ├─ Login.tsx               ⬜ A
   │  ├─ Register.tsx            ⬜ A
   │  ├─ Library.tsx             ⬜ A
   │  ├─ UploadStatus.tsx        ⬜ A
   │  ├─ Reader.tsx              ⬜ D4
   │  ├─ Dashboard.tsx           ⬜ D
   │  └─ Profile.tsx             ⬜ D7
   └─ components/
      ├─ UploadDropzone.tsx      ⬜ A
      ├─ JobProgress.tsx         ⬜ A
      ├─ ReaderPane.tsx          ⬜ D
      ├─ SupportPanel.tsx        ⬜ D
      ├─ QuizPanel.tsx           ⬜ D
      ├─ DashboardCards.tsx      ⬜ D
      └─ SignalOverlay.tsx       ⬜ D
```

## Việc tạo sẵn (A làm ngay, 1 lần)

> **Chưa thực hiện** tại baseline 2026-11-10 — các thư mục dưới đây hiện **chưa tồn tại**.

- Tạo thư mục: `frontend/src/components/`, `frontend/src/lib/`, `frontend/e2e/`.
- Không tạo file rỗng cho toàn bộ danh sách trên; mỗi người tạo file khi nhận task.
- Cập nhật `App.tsx` route `/dashboard` khi D7 bắt đầu (A review).

## Quyền sở hữu nhanh

| Vùng | Owner | Ghi chú |
|---|---|---|
| `backend/app/api`, `core`, `models`, `config`, `schemas/learning.py` | A | người khác PR |
| `backend/app/services/{extract,segment,difficulty,ingest}`, `tests/test_ingest` | B | |
| `backend/app/services/{scoring,quiz,dashboard}`, `tests/test_scoring/test_dashboard`, `src/lib/events.ts` | C | |
| `backend/app/services/{generate,citations}`, `tests/test_citations`, `src/components/{ReaderPane,SupportPanel,QuizPanel,DashboardCards,SignalOverlay}`, `src/pages/{Dashboard,Reader}`, `src/api/contents.ts` | D | |
| `src/{App,Layout,Login,Register,Library,UploadStatus}`, `src/api/{client,auth,documents,learning}`, `src/components/{UploadDropzone,JobProgress}` | A | |

## Task → file tác động (chính)

> Mỗi task ghi 3 nhóm: **Tạo mới** · **Sửa chính** · **Chạm file dùng chung** (bắt buộc review).
> Không liệt kê file sinh tự động (`schema.sql`, lock file, `__pycache__`). Task ✅ đã xong không liệt kê.
> Đường dẫn backend tính từ `backend/`, frontend tính từ `frontend/`.

| Mã | Tạo mới | Sửa chính | File dùng chung (review) |
|---|---|---|---|
| A7 | `app/core/ratelimit.py` (nếu tách) | `app/main.py`, `app/api/auth.py`, `app/api/documents.py`, `app/config.py` | `main.py`, `config.py`, `.env.example`, `requirements.txt` |
| A8 | — | `app/models.py` (Log nếu thiếu), `app/api/auth.py`, `tests/test_auth.py` | `models.py`, `api/auth.py` |
| A9 | `e2e/*.spec.ts`, `playwright.config.ts` | `.github/workflows/ci.yml`, `package.json` | `package.json`, CI |
| B0.8 | `data/fixtures/{documents,events,contents,dashboard}_sample.json`, `labels_sample.csv` | `README.md` | — |
| B2 | — | `app/api/documents.py`, `app/services/extract.py`, `app/config.py`, `tests/test_documents.py` | `api/documents.py`, `config.py`, `test_documents.py` |
| B5 | `app/services/extract.py`, `app/services/segment.py` | `app/services/ingest.py` | `services/ingest.py` |
| B6 | `app/services/difficulty.py` | `app/services/ingest.py`, `tests/test_ingest.py` | — |
| B7-retry | — | `app/api/documents.py`, `app/schemas/documents.py`, `app/services/ingest.py`, `tests/test_documents.py` | `api/documents.py`, `schemas/documents.py`, `test_documents.py` |
| B8 | `scripts/eval_f1.py` | `data/labels/*`, `.github/workflows/ci.yml` (tuỳ chọn) | CI |
| C2 | `src/lib/events.ts` | `src/pages/Reader.tsx`, `src/api/learning.ts` | `Reader.tsx` (D), `api/learning.ts` (A) |
| C3 | `app/services/scoring.py`, `tests/test_scoring.py` | `app/config.py` | `config.py` |
| C4 | — | `app/services/scoring.py`, `app/api/learning.py` | `api/learning.py` (A) |
| C5 | — | `src/lib/events.ts`, `src/pages/Reader.tsx`, `app/services/scoring.py` | `Reader.tsx` (D) |
| C6 | `app/services/quiz.py` | `app/api/learning.py`, `tests/` (quiz) | `api/learning.py` (A) |
| C8 | `tests/test_scoring.py`, `tests/test_dashboard.py` | — | — |
| D1 | `app/services/generate.py` | `app/config.py`, `requirements.txt`, `app/services/ingest.py` | `config.py`, `requirements.txt`, `ingest.py` (B) |
| D2 | `app/services/citations.py`, `tests/test_citations.py` | `app/services/generate.py` | — |
| D3 | — | `app/services/generate.py`, `app/config.py`, `.env.example` | `config.py`, `.env.example`, `models.py` (A) |
| D4 | `src/components/ReaderPane.tsx`, `src/api/contents.ts` | `src/pages/Reader.tsx`, `src/api/documents.ts`, `src/styles.css` | `Reader.tsx` (D), `documents.ts` (A), `styles.css` (A) |
| D5 | `src/components/SupportPanel.tsx` | `src/pages/Reader.tsx`, `src/api/contents.ts`, `src/styles.css` | `Reader.tsx`, `styles.css` |
| D6 | `src/components/QuizPanel.tsx` | `src/pages/Reader.tsx`, `src/api/learning.ts`, `src/styles.css` | `Reader.tsx`, `api/learning.ts` (A), `styles.css` |
| D7 | `src/pages/Dashboard.tsx`, `src/components/DashboardCards.tsx` | `src/App.tsx`, `src/pages/Profile.tsx`, `src/api/learning.ts`, `src/styles.css` | `App.tsx` (A), `api/learning.ts` (A) |
| D8 | `src/components/SignalOverlay.tsx` | `src/pages/Reader.tsx`, `src/lib/events.ts` | `Reader.tsx`, `events.ts` (C) |
| D9 | `scripts/eval_report.py` (nếu cần) | `docs/REPORT_OUTLINE.md`, `docs/EXPERIMENT_LOG_TEMPLATE.md`, `README.md` | — |

### File dùng chung — owner review

| File | Owner |
|---|---|
| `backend/app/{main,config,models}.py`, `app/api/{documents,learning}.py`, `app/schemas/learning.py` | A |
| `backend/app/services/ingest.py` | B |
| `frontend/src/App.tsx`, `src/api/{client,auth,documents,learning}.ts`, `src/styles.css` | A |
| `frontend/src/pages/Reader.tsx` | D |
| `frontend/src/lib/events.ts` | C |
| `.env.example`, `requirements.txt`, `package.json`, `docker-compose.yml` | A |

> Quy tắc: sửa file dùng chung → **PR nhỏ, mô tả rõ lý do, tag owner review**. Không gộp vào PR task lớn nếu không cần.
