# Sơ đồ DB — Web sản phẩm (schema v3)

> Nguồn sự thật: `backend/app/models.py` + migration `0003_product_auth_upload`.
> Hợp đồng chi tiết: `docs/DATA_CONTRACT.md`. DDL đầy đủ: `docs/schema.sql`. Vẽ nhanh: `docs/schema.dbml`.

## 1. Quan hệ

```mermaid
erDiagram
    USERS ||--o{ SESSIONS : "mở phiên"
    USERS ||--o{ DOCUMENTS : "sở hữu"
    USERS ||--o{ REFRESH_TOKENS : "phiên đăng nhập"
    USERS ||--o{ INGEST_JOBS : "tạo job"
    DOCUMENTS ||--o{ INGEST_JOBS : "xử lý"
    DOCUMENTS ||--o{ SESSIONS : "được đọc"
    DOCUMENTS ||--o{ PARAGRAPHS : "chứa"
    PARAGRAPHS ||--o{ SENTENCES : "chứa"
    PARAGRAPHS ||--o{ CONTENTS : "sinh nội dung"
    SESSIONS ||--o{ EVENTS : "ghi log"
    SESSIONS ||--o{ SUGGESTIONS : "đã hiển thị"
    SESSIONS ||--o{ QUIZZES : "lượt làm quiz"
    CONTENTS ||--o{ SUGGESTIONS : "được hiển thị qua"
    CONTENTS ||--o{ QUIZZES : "được làm qua"
    SESSIONS ||--o{ LOGS : "log kỹ thuật"
```

## 2. Enum

| Enum | Giá trị |
|---|---|
| `difficulty_level` | `easy` · `medium` · `hard` |
| `event_type` | `scroll` · `visibility` · `focus` · `blur` · `tab_visible` · `tab_hidden` · `selection` · `repeat_read` · `font_resize` · `zoom` · `dwell` · `abandon` |
| `content_type` | `summary` · `explanation` · `quiz` · `term` |
| `feedback_type` | `helpful` · `not_helpful` · `skipped` |
| `question_type` | `fill_blank` · `true_false` · `matching` |
| `user_role` | `learner` · `admin` |
| `document_visibility` | `private` · `public` |
| `document_status` | `pending` · `processing` · `ready` · `failed` |
| `job_status` | `queued` · `processing` · `ready` · `failed` |

## 3. Bảng mới / thay đổi ở v3

### users — tài khoản + hồ sơ
| Cột | Kiểu | Ràng buộc |
|---|---|---|
| `id` | uuid | PK |
| `email` | varchar(320) | NOT NULL, UNIQUE (lowercase) |
| `password_hash` | varchar(255) | NOT NULL (argon2) |
| `display_name` | varchar(120) | null |
| `role` | user_role | NOT NULL, default `learner` |
| `is_active` | boolean | NOT NULL, default true |
| `reading_speed_wpm` | float | null |
| `threshold` | integer | NOT NULL, default 4, **CHECK 3–8** |
| `ai_generation_count` | integer | NOT NULL, default 0 |
| `ai_generation_reset_at` | timestamptz | null |
| `created_at`, `updated_at` | timestamptz | NOT NULL |

### refresh_tokens — phiên đăng nhập
| Cột | Kiểu | Ràng buộc |
|---|---|---|
| `id` | uuid | PK |
| `user_id` | uuid | FK → users, CASCADE, index |
| `token_hash` | varchar(64) | NOT NULL, UNIQUE, index |
| `expires_at` | timestamptz | NOT NULL |
| `revoked_at` | timestamptz | null |
| `created_at` | timestamptz | NOT NULL |

### ingest_jobs — job nạp/xử lý PDF
| Cột | Kiểu | Ràng buộc |
|---|---|---|
| `id` | uuid | PK |
| `document_id` | uuid | FK → documents, CASCADE, index |
| `user_id` | uuid | FK → users, CASCADE, index |
| `status` | job_status | NOT NULL, default `queued` |
| `stage` | varchar(50) | null |
| `progress` | integer | NOT NULL, default 0 |
| `error` | text | null |
| `attempts` | integer | NOT NULL, default 0 |
| `started_at`, `finished_at` | timestamptz | null |
| `created_at` | timestamptz | NOT NULL |

### documents — thay đổi
| Cột mới | Kiểu | Ràng buộc |
|---|---|---|
| `owner_id` | uuid | FK → users, **SET NULL** (NULL = corpus công khai), index |
| `visibility` | document_visibility | NOT NULL, default `private` |
| `status` | document_status | NOT NULL, default `pending` |
| `original_filename` | varchar(255) | null |
| `storage_path` | varchar(500) | null |
| `size_bytes` | integer | null |

Index `(owner_id, status)`. Giữ: `title`, `num_pages`, `is_single_column`, `split` CHECK `train|test`.

### sessions — thay đổi
| Cột | Kiểu | Ràng buộc |
|---|---|---|
| `user_id` | uuid | FK → users, CASCADE, index (**thay `learner_id`**) |
| `document_id` | uuid | FK → documents, CASCADE, index |
| `session_no` | integer | NOT NULL, default 1 |
| `adaptive_enabled` | boolean | NOT NULL, default true |
| `initial_threshold` | integer | NOT NULL, **CHECK 3–8** |
| `started_at`, `ended_at`, `updated_at` | timestamptz | |

### paragraphs — thay đổi
| Cột | Kiểu | Ràng buộc |
|---|---|---|
| `page_no` | integer | NOT NULL, default 1, index (đồng bộ trang PDF gốc) |
| `bbox` | jsonb | null |
| `intrinsic_level` | difficulty_level | null (**đổi tên từ `difficulty_level`**) |
| `intrinsic_score` | float | null, CHECK 0–1 |

> **Nhãn người không nằm trong DB runtime.** Chỉ có `intrinsic_*` do máy tính; nhãn vàng để ở `data/labels/*.csv` cho script đánh giá.

## 4. Bảng giữ nguyên từ v2

`paragraphs`, `sentences`, `events`, `contents`, `suggestions`, `quizzes`, `logs` giữ thiết kế cũ (xem `docs/DATA_CONTRACT.md` và `docs/schema.sql`). Điểm chính:
- `contents`: nội dung sinh theo đoạn, `citations`/`options` JSONB, `model`, `prompt_version`, `is_valid`.
- `suggestions`: bản ghi đã hiển thị, UNIQUE `(session_id, content_id)`.
- `quizzes`: lượt làm, `round_no` CHECK 1–2, SELECTED answer + is_correct.
- `events`: 12 loại, `value` JSONB, index `(session_id, occurred_at)` và `(session_id, event_type)`.

## 5. Quy tắc xóa

```
users ─┬─> sessions ─┬─> events/suggestions/quizzes (CASCADE)
       │             └─> logs (SET NULL)
       ├─> refresh_tokens (CASCADE)
       ├─> ingest_jobs (CASCADE)
       └─> documents.owner_id (SET NULL)

documents ─┬─> paragraphs ─┬─> sentences/contents ──> suggestions/quizzes
           ├─> ingest_jobs
           └─> sessions
```

## 6. Ghi chú

- `contents.citations` là JSONB nên không FK tới `sentences`; validate ở app.
- `suggestions`/`quizzes` gắn với `user_id` qua `sessions`; kiểm tra quyền ở API (404 nếu không sở hữu).
- Nhãn annotator, SUS/Likert, tập tóm tắt tham chiếu: để ở file.
