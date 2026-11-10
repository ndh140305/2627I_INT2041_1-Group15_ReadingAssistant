# API v1 Contract — LOCKED (2026-11-10)

## 1. Endpoint

| Method | Path | Dùng cho |
|---|---|---|
| GET | `/api/health` | healthcheck |
| POST | `/api/auth/register` | đăng ký |
| POST | `/api/auth/login` | access token + Set-Cookie refresh |
| POST | `/api/auth/refresh` | rotate refresh |
| POST | `/api/auth/logout` | thu hồi refresh |
| GET | `/api/auth/me` | user hiện tại |
| POST | `/api/documents` | upload PDF (multipart) → `{document_id, job_id}` |
| GET | `/api/documents` | danh sách của mình + public |
| GET/DELETE | `/api/documents/{id}` | chi tiết / xoá (owner) |
| GET | `/api/documents/{id}/status` | tiến trình job |
| GET | `/api/documents/{id}/paragraphs` | đoạn + `intrinsic_score`/`intrinsic_level` |
| GET | `/api/paragraphs/{id}` | đoạn + câu + contents |
| GET | `/api/paragraphs/{id}/contents` | nội dung đã sinh |
| POST | `/api/sessions` | mở phiên (`adaptive_enabled`) |
| GET | `/api/sessions/{id}` | chi tiết phiên |
| POST | `/api/sessions/{id}/events` | batch sự kiện (atomic) |
| GET | `/api/sessions/{id}/dashboard` | 4 chỉ số |
| POST | `/api/suggestions/{id}/feedback` | phản hồi gợi ý |
| POST | `/api/quizzes` | tạo quiz theo đoạn/vòng |
| POST | `/api/quizzes/{id}/answer` | nộp đáp án |
| GET/PATCH | `/api/me/profile` | hồ sơ + ngưỡng |
| GET | `/api/admin/jobs` | admin: danh sách job |
| GET | `/api/admin/users` | admin: danh sách user |

## 2. Quy ước chung

- Prefix `/api`, **không** version trong path cho v1.
- Lỗi: `{ "detail": "..." }`.
- Danh sách: `?limit=&offset=`, trả `{ "items": [], "total": 0 }`.
- Thời gian ISO-8601 UTC; id là UUID string.
- Auth: `Authorization: Bearer <access_token>`; refresh qua cookie `httpOnly` (`/api/auth`).

## 3. Mã lỗi

| Code | Khi nào |
|---|---|
| 401 | thiếu/sai token, refresh không hợp lệ |
| 403 | không phải admin (endpoint admin), tài khoản bị khoá |
| 404 | không tồn tại **hoặc** không sở hữu (chống dò id) |
| 409 | email trùng, quiz vòng đã tồn tại |
| 413 | file vượt `MAX_UPLOAD_MB` |
| 422 | không phải PDF, scan/encrypted, quá `MAX_PAGES`, event sai |
| 429 | vượt rate limit |

## 4. Trách nhiệm

- **A** giữ contract + auth/ownership.
- **B/C/D** thêm endpoint mới phải cập nhật file này trước khi code.
