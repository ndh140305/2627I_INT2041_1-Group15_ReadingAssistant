# Việc chốt hợp đồng — Hướng sản phẩm (Bootstrap v2)

> **Thay thế** bản bootstrap cũ (theo WP1–WP11, schema v2, bảng `learners`).
> Plan hiện hành: `plan/product-web-app.md`. Schema hiện hành: `docs/DATA_CONTRACT.md` — **v3**, migration `0003_product_auth_upload`.
> Người điều phối: **TV1 (workstream A)**; mỗi workstream review phần liên quan. Không còn mô hình "một người làm toàn bộ bootstrap".

Cổng kiểm soát: **B0.2–B0.4 xong trước khi C/D code song song.** B0.5–B0.8 xong trước tuần 3.

## Trạng thái hợp đồng

| Hợp đồng | Trạng thái | Nguồn chính |
|---|---|---|
| Schema DB v3: `users`, `refresh_tokens`, `ingest_jobs`, ownership, `intrinsic_level` | ✅ chốt | `docs/DATA_CONTRACT.md`, `0003` |
| Auth API + refresh cookie | ✅ chốt | plan §5, §8 |
| Documents API (upload/list/status/paragraphs) | ✅ chốt | plan §5 |
| Event payload (B0.2) | ✅ chốt — `docs/CONTRACTS/events.md` | mục B0.2 |
| Content/quiz shape (B0.3) | ✅ chốt — `docs/CONTRACTS/content.md` | mục B0.3 |
| API v1 (B0.4) | ✅ chốt — `docs/CONTRACTS/api.md` | mục B0.4 |
| Config/env + phiên bản (B0.6/B0.7) | ✅ chốt — `docs/CONTRACTS/config.md` | mục B0.6 |
| Eval set & nhãn (B0.5) | ✅ xong — `data/labels/labels_human.csv` (388 đoạn, D-40) | mục B0.5 |
| Quyết định sản phẩm | ✅ chốt — `docs/DECISIONS.md` | — |
| Fixtures | ⬜ bổ sung (A tạo trước tuần 3) | mục B0.8 |

## B0.2 — Hợp đồng sự kiện (event payload)

**Vì sao trước:** cột `events.value` là JSON tự do — nếu mỗi người đặt key khác nhau thì C không tính được điểm, D không vẽ được overlay.

**Kết quả bàn giao:** `docs/CONTRACTS/events.md` + schema Pydantic.

**Enum `event_type`:** `scroll`, `visibility`, `focus`, `blur`, `tab_visible`, `tab_hidden`, `selection`, `repeat_read`, `font_resize`, `zoom`, `dwell`, `abandon`.

**Payload bắt buộc trong `value`:**

| `event_type` | `value` bắt buộc | `paragraph_id` |
|---|---|---|
| `scroll` | `scroll_pct: 0..1`, `viewport_pct: 0..1` | có thể null |
| `visibility` | `visible: bool`, `ratio: 0..1` | bắt buộc |
| `focus` / `blur` | `{}` | null |
| `tab_visible` / `tab_hidden` | `{}` | null |
| `selection` | `text`, `char_start`, `char_end`, `sentence_ordinal?` | bắt buộc |
| `repeat_read` | `sentence_ordinal`, `count` | bắt buộc |
| `font_resize` | `font_px: int` | null |
| `zoom` | `zoom: float` | null |
| `dwell` | `dwell_ms: int`, `baseline_ms: int`, `ratio: float` | bắt buộc |
| `abandon` | `progress_pct: 0..1` | bắt buộc |

**Batch API — ATOMIC:** `POST /api/sessions/{session_id}/events`

```json
{ "events": [ { "type": "dwell", "paragraph_id": "…", "value": {"dwell_ms": 9000, "baseline_ms": 4000, "ratio": 2.25}, "occurred_at": "2026-11-07T10:00:00Z" } ] }
```

- Nếu **bất kỳ** phần tử sai (sai enum, thiếu field, `paragraph_id` không thuộc tài liệu của phiên) → **422 và không ghi phần tử nào**.
- Hợp lệ → trả `{ "accepted": 12 }`. (Bản cũ "bỏ phần tử lỗi" đã bị loại — trái với `docs/DATA_CONTRACT.md` và tiêu chí nghiệm thu plan §13.4.)

**Đơn vị:** thời gian `ms`, phần trăm `0..1`, thời điểm ISO-8601 UTC.

## B0.3 — Hợp đồng nội dung sinh (content/quiz)

**Vì sao trước:** C (engine), D (sinh nội dung), UI phải cùng một shape.

**Kết quả bàn giao:** `docs/CONTRACTS/content.md` + Pydantic schema.

**Quyết định đã chốt (B):** tách `contents` (sinh theo đoạn) và `suggestions` (bản ghi đã hiển thị cho session); `quizzes` trỏ `contents` và lưu lượt làm.

**Content/suggestion trả về API:**

```json
{
  "id": "uuid",
  "paragraph_id": "uuid",
  "type": "summary | explanation | term | quiz",
  "target": "thuật ngữ (chỉ type=term)",
  "content": "…",
  "citations": [ { "sentence_id": "uuid", "char_start": 12, "char_end": 87, "quote": "…" } ],
  "is_valid": true
}
```

- `type` lấy từ `contents.type` (bảng `suggestions` không lưu `type`).
- Mọi nội dung phải có **≥1 citation**; thiếu → `is_valid=false`.

**Quiz trả về API:**

```json
{
  "id": "uuid",
  "paragraph_id": "uuid",
  "round_no": 1,
  "question_type": "fill_blank | true_false | matching",
  "question": "…",
  "options": {},
  "source_sentence": "…",
  "is_correct": null
}
```

- `fill_blank.options`: `null`; `true_false.options`: `{"choices": ["true","false"]}`; `matching.options`: `{"left": [...], "right": [...]}`.
- `source_sentence` của quiz phải là **nguyên văn** một câu trong `sentences.text`.

## B0.4 — Hợp đồng API v1 (sản phẩm)

**Kết quả bàn giao:** `docs/CONTRACTS/api.md` + Pydantic request/response.

| Method | Path | Dùng cho |
|---|---|---|
| GET | `/api/health` | healthcheck |
| POST | `/api/auth/register` | đăng ký (email + mật khẩu) |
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
| POST | `/api/sessions` | mở phiên (kèm `adaptive_enabled`) |
| GET | `/api/sessions/{id}` | chi tiết phiên |
| POST | `/api/sessions/{id}/events` | batch sự kiện (B0.2, atomic) |
| GET | `/api/sessions/{id}/dashboard` | 4 chỉ số |
| POST | `/api/suggestions/{id}/feedback` | phản hồi gợi ý |
| POST | `/api/quizzes` | tạo quiz theo đoạn/vòng |
| POST | `/api/quizzes/{id}/answer` | nộp đáp án |
| GET/PATCH | `/api/me/profile` | hồ sơ + ngưỡng |
| GET | `/api/admin/jobs` | admin: danh sách job |
| GET | `/api/admin/users` | admin: danh sách user |

**Quy ước chung:** lỗi `{ "detail": "..." }`; danh sách `?limit=&offset=` trả `{ "items": [], "total": 0 }`; thời gian ISO-8601 UTC; id là UUID string; prefix `/api`, không version trong path.

## B0.5 — Eval set & nhãn (chỉ offline, không vào DB runtime) — ✅ Xong (D-40)

**Vì sao:** phục vụ báo cáo F1; **cấm** đưa nhãn người vào bảng runtime.

- Eval set gồm **8 bài arXiv** (186 đoạn có nhãn) + **45 bài VOA Learning English** (202 đoạn, public domain, D-31) → tổng **388 đoạn**; chia `train` (302) / `test` (86) **theo nguyên tài liệu** (cột "Tập" của `data/sources.md`, quy tắc D-30).
- File nhãn cuối: `data/labels/labels_human.csv` (UTF-8 có BOM, đầy đủ cột `paragraph_id,label,annotator,split,notes,text` để CI chấm được khi không có PDF arXiv).
- `label ∈ {1,2,3}` (= easy/medium/hard); quy trình thực tế ghi nhận tại **D-40** (`docs/DECISIONS.md`) kèm hạn chế không có kappa 2 người độc lập.
- Id ổn định `docNN:pNNN` / `voaNN:pNNN` trong file; sinh bằng `backend/scripts/export_label_sheet.py`, rubric tại `docs/labels_rubric.md`.

## B0.6 — Cấu hình & biến môi trường

**Kết quả bàn giao:** `.env.example` + `backend/app/config.py` cùng tên/key.

| Key | Mặc định | Dùng ở |
|---|---|---|
| `DATABASE_URL` | postgres… | toàn backend |
| `CORS_ORIGINS` | `["http://localhost:5173"]` | API |
| `JWT_SECRET` | đổi khi deploy | auth |
| `ACCESS_TOKEN_MINUTES` / `REFRESH_TOKEN_DAYS` | 15 / 7 | auth |
| `COOKIE_SECURE` | false (true khi HTTPS) | refresh cookie |
| `MAX_UPLOAD_MB` | 25 | upload |
| `MAX_PAGES` | 100 | upload/ingest (vượt → 422) |
| `MAX_PARAGRAPHS` | 400 | ingest |
| `MAX_GENERATION_PARAGRAPHS` | 60 | sinh nội dung |
| `STORAGE_ROOT` | `data/uploads` | lưu PDF |
| `GEMINI_API_KEY` / `GEMINI_MODEL` | — / `gemini-2.0-flash` | sinh nội dung |
| `AI_DAILY_CALL_LIMIT` / `AI_DAILY_PARAGRAPH_LIMIT` | 25 / 200 | quota Gemini/ngày/user |
| `THRESHOLD_DEFAULT` / `THRESHOLD_MIN` / `THRESHOLD_MAX` | 4 / 3 / 8 | thích ứng |
| `WPM_MIN` / `WPM_MAX` | 120 / 350 | baseline thời gian |
| `DWELL_SLOW_RATIO` / `DWELL_VERY_SLOW_RATIO` / `DWELL_CAP_RATIO` | 1.5 / 3.0 / 4.0 | dwell detection |

## B0.7 — Pin phiên bản

- `requirements.txt` pin: các thư viện đã dùng; `spacy`, `textstat`, `wordfreq`, `sumy`, `google-genai`, `scikit-learn`, `rouge-score` **pin tại PR đầu** của workstream dùng nó.
- `package.json` pin: `react`, `react-router-dom`, `vite`; `react-pdf` pin tại PR đầu của D4.
- Không nâng version giữa chừng. Chi tiết: `docs/CONTRACTS/config.md`.

## B0.8 — Fixtures để 3 nhánh chạy độc lập

`data/fixtures/`:
- `documents_sample.json` — 1 tài liệu, 5 đoạn, 12 câu (đủ shape v3).
- `events_sample.json` — mỗi `event_type` 1 ví dụ (B0.2).
- `contents_sample.json` — summary/explanation/term/quiz mỗi loại 1 (B0.3).
- `dashboard_sample.json` — 4 chỉ số + trạng thái rỗng.
- `labels_sample.csv` — 10 dòng (B0.5).

## Định nghĩa hoàn thành của Bootstrap

- [ ] B0.2–B0.4 xong → mở cổng cho C (event/quiz) và D (content/UI).
- [ ] B0.5–B0.8 xong → mở cổng cho eval và fixtures.
- [ ] `pytest` + `ruff` + `black` + `npm run lint` xanh sau khi thêm schema.
- [ ] 4 người đọc xong `docs/CONTRACTS/` và comment xác nhận trong PR trước khi nhận task.
