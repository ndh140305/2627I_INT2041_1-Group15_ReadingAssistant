# Kế hoạch cải tiến: phiên đọc, xem chi tiết phiên, tiến độ tài liệu

> Xuất phát từ phản hồi: "có lịch sử phiên nhưng không xem được thông tin của phiên".
> Hiện trạng: `Profile` chỉ liệt kê `Phiên N · tên tài liệu · ngày · badge Adaptive/Thường` (không bấm được);
> `Dashboard` chỉ chọn phiên trong `<select>` và hiện 4 thẻ; không có trang/endpoint chi tiết phiên;
> `sessions.ended_at` có cột nhưng chưa bao giờ được set; không có thống kê cộng dồn nhiều phiên cho một tài liệu.

Mục tiêu: người dùng bấm vào một phiên là thấy **đã đọc gì, làm gì, kết quả ra sao**, và thấy được **tiến độ tổng của tài liệu** thay vì từng mảnh rời rạc.

---

## Giai đoạn 1 — Xem chi tiết một phiên (ưu tiên cao)

### Backend

1. **`GET /api/sessions/{id}/detail`** (owner-only, dùng `get_owned_session`), trả:
   - phiên: `id, session_no, document_id, document_title, adaptive_enabled, initial_threshold, started_at, ended_at, duration_seconds`;
   - 4 chỉ số của dashboard (tái dùng `services/dashboard.session_dashboard`);
   - `paragraphs`: danh sách đoạn văn xuôi đã đọc trong phiên (từ `events.visibility` ratio ≥0.5), kèm `ordinal, page_no, level, intrinsic_score, text_snippet` (cắt ~120 ký tự);
   - `quizzes`: các quiz đã làm trong phiên (vòng, dạng, đúng/sai/partial, câu nguồn);
   - `terms`: các thuật ngữ đã tra (đoạn, target, thời điểm);
   - `events_summary`: đếm theo `event_type` để thấy phiên có bao nhiêu tín hiệu.
2. **Kết thúc phiên**: `PATCH /api/sessions/{id}` cho phép set `ended_at` (hoặc `POST /api/sessions/{id}/end`); khi tạo phiên mới cho cùng user+document thì tự đóng các phiên cũ chưa có `ended_at`. Reader gọi `end` khi unmount (best-effort, không chặn UI).
3. Test: mở phiên → ghi vài event visibility/quiz → `detail` trả đúng số đoạn đã đọc, quiz, tổng quan; user khác truy cập → 404.

### Frontend

4. **Route `/sessions/:id`** (`SessionDetail.tsx`):
   - Header: tên tài liệu (link mở Reader), `Phiên N`, thời gian bắt đầu → kết thúc (hoặc "đang diễn ra"), badge Adaptive/Thường, ngưỡng ban đầu;
   - 4 thẻ chỉ số (tái dùng `DashboardCards`);
   - Danh sách đoạn đã đọc (ordinal, trang, badge độ khó, trích đoạn) — bấm nhảy tới Reader (nếu có thể, hoặc mở tài liệu);
   - Danh sách quiz (vòng, kết quả, đáp án) và thuật ngữ đã tra;
   - Nút **Xem lại phiên này** (mở Reader) và **Quay lại lịch sử**.
5. **Profile → Lịch sử phiên**: mỗi dòng thành link tới `/sessions/:id`, thêm nhóm theo tài liệu (tên tài liệu là tiêu đề nhóm), hiện thời lượng và số đoạn đã đọc (nếu API trả kèm).
6. **Dashboard**: thêm nút **Chi tiết phiên** cạnh select; nhận query `?session=<id>` để mở đúng phiên từ trang khác.

**Nghiệm thu GĐ1**: từ Hồ sơ bấm "Phiên 2" → thấy đúng tài liệu, thời gian, đoạn đã đọc, quiz đã làm; API trả `duration_seconds`; không lộ dữ liệu của user khác.

---

## Giai đoạn 2 — Tiến độ theo tài liệu (cộng dồn các phiên)

Vấn đề: Dashboard chỉ xem một phiên; đọc lại 3 lần thì không thấy "đã đọc bao nhiêu phần tài liệu".

### Backend

7. **`GET /api/documents/{id}/progress`** (owner):
   - `total_prose_paragraphs`, `read_paragraphs` (distinct đoạn văn xuôi có `visibility` ratio ≥0.5 qua **mọi phiên** của user), `mastered_paragraphs` (quiz vòng cuối đúng, lấy lần làm gần nhất theo đoạn), `quiz_accuracy_last`, `sessions_count`, `last_read_at`, `terms_looked_up` (distinct đoạn);
   - thêm `services/progress.py`, tái dùng logic `dashboard.py`; test riêng.

### Frontend

8. **Library**: mỗi thẻ tài liệu hiện thanh tiến độ "Đã đọc x/y đoạn" (lấy từ progress; có thể gọi khi mở thư viện).
9. **Dashboard**: hai tab **"Tài liệu"** (tổng hợp cộng dồn, chọn tài liệu) và **"Theo phiên"** (như hiện tại). Tab Tài liệu có nút mở chi tiết tài liệu/tiến độ.
10. Tuỳ chọn: **`GET /api/documents/{id}/sessions`** trả danh sách phiên của riêng tài liệu đó để nhóm trong trang chi tiết.

**Nghiệm thu GĐ2**: đọc cùng tài liệu 2 phiên → tiến độ cộng dồn không giảm; quiz đúng ở phiên sau cập nhật "đã nắm".

---

## Giai đoạn 3 — Làm adaptive "đáng thấy" hơn (tùy chọn)

11. **Bật/tắt Adaptive không đẻ phiên mới**: thêm `PATCH /api/sessions/{id}` cập nhật `adaptive_enabled` trên phiên hiện tại (UI đổi cờ, không tăng `session_no`). Chỉ tạo phiên mới khi bấm "Bắt đầu phiên mới" hoặc quá 2 giờ không hoạt động. Cập nhật Dashboard/Lịch sử phiên cho nhất quán.
12. **Hiển thị điểm adaptive trên UI thường** (không cần `?debug=1`): bật/tắt "Hiện tín hiệu" trong toolbar; đoạn đang xem hiện `score/ngưỡng` nhỏ hoặc thanh tiến độ tới ngưỡng, kèm lý do rút gọn (`dwell×1.5 select×2`).
13. **Ghi nhớ tín hiệu qua phiên** (nếu muốn học thật):
    - bảng `paragraph_signals (user_id, paragraph_id, visits, selections, slow_reads, last_session_id, updated_at)` cập nhật khi kết thúc phiên, hoặc tính từ `events` khi tạo phiên mới;
    - dùng làm điểm cộng nhỏ/ưu tiên khi chấm ở lần đọc sau; đồng thời tránh bật popup lặp lại trong vài ngày.
14. **Ghi nhật ký quyết định popup** (server-side): event/Log `popup_shown`, `popup_response` để Dashboard/thống kê biết popup có tác dụng; hiện chỉ có event hành vi thô.

---

## Giai đoạn 4 — Dọn dữ liệu & chi tiết nhỏ

15. `sessions.ended_at` được set khi rời Reader hoặc khi mở phiên mới; Dashboard/Profile hiện thời lượng.
16. Hiển thị `model_used` / nhãn "nội dung tạm (fallback)" khi `contents.model = 'fallback'` để người dùng biết chất lượng.
17. Xoá/ẩn phiên trống (0 event, 0 quiz) khỏi lịch sử hoặc gộp vào ngày.
18. E2E: thêm bước vào Hồ sơ → bấm một phiên → kiểm tra trang chi tiết; backend tests cho detail/progress.

---

## Thứ tự làm đề xuất

| Ưu tiên | Việc | Ghi chú |
|---|---|---|
| P0 | GĐ1 mục 1–6: API detail + trang `/sessions/:id` + link từ Hồ sơ/Dashboard | Giải quyết trực tiếp phản hồi "không xem được thông tin phiên" |
| P1 | GĐ1 mục 2: `ended_at` + đóng phiên cũ | Có thời lượng, dữ liệu phiên sạch |
| P1 | GĐ2 mục 7–9: progress theo tài liệu + tab Dashboard | Giải quyết "vô dụng" của phiên: thấy tiến bộ thật |
| P2 | GĐ3 mục 11–12: adaptive không đẻ phiên + hiển thị score | Làm adaptive thấy được trong demo |
| P3 | GĐ3 mục 13–14, GĐ4 | Cần thiết kế bảng mới/thống kê, làm sau khi các phần trên ổn |

## Quyết định cần chốt trước khi code

- Có đổi hành vi toggle Adaptive sang `PATCH` phiên hiện tại không (ảnh hưởng cách Dashboard/Lịch sử phiên nhóm dữ liệu)?
- Trang chi tiết phiên là **route riêng** `/sessions/:id` hay **modal trong Hồ sơ**? (đề xuất route riêng, dùng lại được từ Dashboard.)
- "Đã nắm" tính theo quiz vòng cuối của **phiên gần nhất** hay của **mọi phiên**? (đề xuất phiên gần nhất có quiz cho đoạn đó.)
