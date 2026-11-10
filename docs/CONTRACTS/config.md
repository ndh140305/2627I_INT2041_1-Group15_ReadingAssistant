# Config & Version Contract — LOCKED (2026-11-10)

## 1. Biến môi trường

| Key | Mặc định | Dùng ở |
|---|---|---|
| `DATABASE_URL` | `postgresql+psycopg://…` | backend |
| `CORS_ORIGINS` | `["http://localhost:5173"]` | API |
| `JWT_SECRET` | (đổi khi deploy) | auth |
| `ACCESS_TOKEN_MINUTES` / `REFRESH_TOKEN_DAYS` | 15 / 7 | auth |
| `COOKIE_SECURE` | false (true khi HTTPS) | refresh cookie |
| `MAX_UPLOAD_MB` | 25 | upload |
| `MAX_PAGES` | 100 (vượt → 422) | upload/ingest |
| `MAX_PARAGRAPHS` | 400 | ingest |
| `MAX_GENERATION_PARAGRAPHS` | 60 | sinh nội dung |
| `STORAGE_ROOT` | `data/uploads` | lưu PDF |
| `GEMINI_API_KEY` / `GEMINI_MODEL` | — / `gemini-2.0-flash` | sinh nội dung |
| `AI_DAILY_CALL_LIMIT` | 25 | quota Gemini (batch/ngày/user) |
| `AI_DAILY_PARAGRAPH_LIMIT` | 200 | quota Gemini (đoạn/ngày/user) |
| `THRESHOLD_DEFAULT` / `THRESHOLD_MIN` / `THRESHOLD_MAX` | 4 / 3 / 8 | thích ứng |
| `WPM_MIN` / `WPM_MAX` | 120 / 350 | baseline thời gian |
| `DWELL_SLOW_RATIO` / `DWELL_VERY_SLOW_RATIO` / `DWELL_CAP_RATIO` | 1.5 / 3.0 / 4.0 | dwell detection |

> Ghi chú: hai key quota (`AI_DAILY_CALL_LIMIT`, `AI_DAILY_PARAGRAPH_LIMIT`) là hợp đồng mới — thêm vào `.env.example` + `config.py` khi triển khai D3 (quota).

## 2. Phiên bản

- Backend đã pin trong `requirements.txt` (fastapi, sqlalchemy, pymupdf, PyJWT, argon2-cffi…).
- Các thư viện còn lại (`spacy`, `textstat`, `wordfreq`, `sumy`, `google-genai`, `scikit-learn`, `rouge-score`) và frontend (`react-pdf`) **pin tại PR đầu tiên** của workstream dùng nó; không nâng version giữa chừng.
- Model Gemini chốt: `gemini-2.0-flash`.

## 3. Trách nhiệm

- **A** giữ `.env.example` + `config.py` đồng bộ.
- Ai thêm key mới phải cập nhật cả file này + `.env.example` + `config.py` trong cùng PR.
