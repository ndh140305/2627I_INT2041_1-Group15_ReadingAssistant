# DB Contract — Web sản phẩm (schema v3)

> Trạng thái: **đã chốt sau migration `0003_product_auth_upload`**.
> Mọi thay đổi schema phải kèm migration mới + cập nhật file này.
> Sơ đồ: `docs/schema.md` (Mermaid), `docs/schema.dbml` (dbdiagram.io), DDL đầy đủ: `docs/schema.sql`.

## Nguyên tắc ACID

| Thuộc tính | Cách đảm bảo |
|---|---|
| **Atomicity** | `get_db()` commit khi request thành công, rollback khi exception. Batch sự kiện nằm trong một transaction. Job nền dùng transaction riêng theo từng stage. |
| **Consistency** | FK + UNIQUE + CHECK ở DB (xem dưới). |
| **Isolation** | READ COMMITTED; cập nhật `users.threshold` dùng `SELECT ... FOR UPDATE`. |
| **Durability** | PostgreSQL `synchronous_commit=on` + volume `pgdata`; PDF lưu volume `uploads`. |

## Enum

| Enum | Giá trị |
|---|---|
| `difficulty_level` | `easy`, `medium`, `hard` |
| `intrinsic_confidence` | `low`, `medium`, `high`, `na` |
| `event_type` | `scroll`, `visibility`, `focus`, `blur`, `tab_visible`, `tab_hidden`, `selection`, `repeat_read`, `font_resize`, `zoom`, `dwell`, `abandon` |
| `content_type` | `summary`, `explanation`, `quiz`, `term` |
| `feedback_type` | `helpful`, `not_helpful`, `skipped` |
| `question_type` | `fill_blank`, `true_false`, `matching` |
| `user_role` | `learner`, `admin` |
| `document_visibility` | `private`, `public` |
| `document_status` | `pending`, `processing`, `ready`, `failed` |
| `job_status` | `queued`, `processing`, `ready`, `failed` |

## Bảng — thay đổi v3

### `users` (mới, thay `learners`)
- `email` UNIQUE (lowercase), `password_hash` (argon2), `display_name`, `role`, `is_active`.
- `threshold` CHECK 3–8, `reading_speed_wpm`.
- `ai_generation_count`, `ai_generation_reset_at` — hạn mức sinh nội dung/ngày.
- `created_at`, `updated_at`.

### `refresh_tokens` (mới)
- `user_id` FK CASCADE, `token_hash` UNIQUE, `expires_at`, `revoked_at`.
- Lưu **hash** của refresh token, không lưu token thô. Rotate khi refresh, thu hồi khi logout.

### `ingest_jobs` (mới)
- `document_id` FK CASCADE, `user_id` FK CASCADE.
- `status` (`queued`/`processing`/`ready`/`failed`), `stage`, `progress` 0–100, `error`, `attempts`.
- `started_at`, `finished_at`, `created_at`.

### `documents`
- Mới: `owner_id` FK users **SET NULL** (NULL = corpus công khai), `visibility`, `status`, `original_filename`, `storage_path`, `size_bytes`.
- Index `(owner_id, status)`.
- `split` CHECK `train|test` (dùng cho eval set).

### `sessions`
- `learner_id` → **`user_id`** FK users CASCADE.
- `session_no` (phiên 1/2), `adaptive_enabled` (cờ đối chứng), `initial_threshold` CHECK 3–8.

### `paragraphs`
- Mới: `page_no` NOT NULL (đồng bộ trang PDF gốc), `bbox` jsonb.
- `difficulty_level` → **`intrinsic_level`** (điểm máy). **Nhãn người không vào DB runtime**, chỉ ở `data/labels/*.csv`.
- Mới (D-29): `intrinsic_score` float CHECK 0–1, `intrinsic_confidence` enum `low|medium|high|na`, `model_used` varchar (`deberta+lr|surface+lr|fog`). Đoạn `is_prose=false` → score/level NULL, confidence `na`.

### `contents` / `suggestions` / `quizzes` / `events` / `logs`
- Giữ nguyên thiết kế v2 (nội dung sinh theo đoạn ↔ bản ghi hiển thị/lượt làm).
- `events.value`, `logs.meta`, `contents.citations/options` là JSONB.

## Quy tắc truy cập

- Mọi endpoint tài liệu/session/đoạn phải kiểm tra `owner_id == user.id` hoặc `visibility == public`; sai → **404**.
- Upload: chỉ PDF (`%PDF-`), ≤ `MAX_UPLOAD_MB`, ≤ `MAX_PAGES`.
- Xóa document (owner) → cascade paragraphs/sessions/contents; `events.paragraph_id` SET NULL.

## Transaction & concurrency

- Không commit thủ công trong service API; `get_db()` commit cuối request.
- Batch events: một `add_all` + một commit; lỗi bất kỳ → không ghi event nào.
- Đổi ngưỡng: `SELECT ... FOR UPDATE` rồi cộng/trừ trong khoảng 3–8.
- Job ingest: commit theo từng stage để UI thấy tiến trình; lỗi → rollback + ghi `failed`.

## Lịch sử migration

| Revision | Nội dung |
|---|---|
| `0001_initial_schema` | 9 bảng ban đầu |
| `0002_content_and_constraints` | tách `contents`, CHECK, JSONB, index |
| `0003_product_auth_upload` | `users`, `refresh_tokens`, `ingest_jobs`; bỏ `learners`; `sessions.user_id`; `documents` ownership/storage; `paragraphs.page_no` |

## Giới hạn đã biết

- `contents.citations` là JSONB nên không FK tới `sentences`; validate ở app.
- Chưa có bảng lưu kết quả đánh giá (SUS, chỉ số) — để ở file.
- BackgroundTasks chạy trong process API; restart giữa job → startup reaper đánh dấu `failed`.
