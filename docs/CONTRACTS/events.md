# Event Contract — LOCKED (2026-11-10)

> Trạng thái: **ĐÃ CHỐT**. Mọi thay đổi phải có PR + review của TV3 (C) và TV1 (A).
> Chủ trì: TV3 (C). Review: TV1 (A). Tiêu thụ: C (scoring), D (overlay/debug).

## 1. Enum `event_type`

`scroll`, `visibility`, `focus`, `blur`, `tab_visible`, `tab_hidden`, `selection`, `repeat_read`, `font_resize`, `zoom`, `dwell`, `abandon`.

## 2. Payload bắt buộc trong `value`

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

## 3. Quy tắc gửi

- `POST /api/sessions/{session_id}/events`, tối đa **200** event/request.
- **Atomic**: toàn bộ event ghi trong 1 transaction; **bất kỳ event sai → 422 và không ghi event nào**.
- `paragraph_id` (nếu có) phải thuộc document của session; sai → 422.
- `occurred_at` ISO-8601 UTC; thiếu thì server dùng thời điểm nhận.
- Đơn vị: thời gian `ms`, phần trăm `0..1`.
- Response: `{ "accepted": <int> }`.
- Sai quyền/session → 404; chưa đăng nhập → 401.

## 4. Ví dụ

```json
{
  "events": [
    {
      "type": "dwell",
      "paragraph_id": "3f2c…",
      "value": { "dwell_ms": 9000, "baseline_ms": 4000, "ratio": 2.25 },
      "occurred_at": "2026-11-07T10:00:00Z"
    }
  ]
}
```

## 5. Trách nhiệm

- **C**: SDK frontend + engine scoring.
- **A**: endpoint validate + transaction.
- **D**: dùng tín hiệu để hiện overlay/popup.
