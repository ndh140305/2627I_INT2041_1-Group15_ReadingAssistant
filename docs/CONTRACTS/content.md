# Content & Quiz Contract — LOCKED (2026-11-10)

> Trạng thái: **ĐÃ CHỐT**. Chủ trì: TV4 (D). Review: TV3 (C).

## 1. Content / Suggestion trả về API

```json
{
  "id": "uuid",
  "paragraph_id": "uuid",
  "type": "summary | explanation | term | quiz",
  "target": "thuật ngữ (chỉ type=term, còn lại null)",
  "content": "…",
  "citations": [
    { "sentence_id": "uuid", "char_start": 12, "char_end": 87, "quote": "…" }
  ],
  "is_valid": true
}
```

Quy tắc:
- `type` lấy từ `contents.type`; bảng `suggestions` **không** lưu `type`.
- Mọi content phải có **≥1 citation**; thiếu → `is_valid = false`.
- `citations` trỏ tới câu nguồn trong `sentences` (đơn vị ký tự).
- Nội dung fallback CPU: `model = "fallback"`, `prompt_version = "v1"`.

## 2. Quiz trả về API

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

`options` theo dạng câu hỏi:
- `fill_blank`: `null`.
- `true_false`: `{ "choices": ["true", "false"] }`.
- `matching`: `{ "left": [...], "right": [...] }`.

Quy tắc:
- `source_sentence` phải là **nguyên văn** một câu trong `sentences.text`.
- Mỗi `(session, content, round_no)` chỉ một lượt; `round_no ∈ {1,2}`.
- Chấm đáp án: chuẩn hoá `strip().lower()` rồi so khớp tuyệt đối với `answer`.
- Sai → UI hiện nguyên văn `source_sentence`.

## 3. Quy tắc 2 vòng (do C định nghĩa, D hiển thị)

- Sai hết vòng 1 → vòng 2 đổi dạng câu hỏi.
- Đúng một phần → giữ dạng, hỏi lại.
- Dừng sau 2 vòng; ghi đoạn "chưa nắm" khi sai.

## 4. Trách nhiệm

- **D**: sinh nội dung (Gemini + fallback), kiểm tra trích dẫn, quota/cache.
- **C**: tiêu thụ content cho quiz + tín hiệu.
- **A/D**: UI đọc đúng shape.
