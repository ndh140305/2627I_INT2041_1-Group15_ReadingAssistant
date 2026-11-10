# Khung báo cáo — Trợ lý đọc hiểu tài liệu học thuật (báo cáo gọn)

> Theo hướng sản phẩm trong `plan/product-web-app.md` (§2, §11 tuần 6) và task **D9**.
> Phạm vi đánh giá là **gọn**: F1 trên 8 tài liệu có nhãn + usability nhanh 3–5 người + demo tài liệu thứ 9.
> Không làm đánh giá học thuật đầy đủ (kappa 2 người, 5–10 người × 2 phiên) — nằm ngoài phạm vi (§15).

## 1. Mở đầu / Bài toán / Người dùng
- Vấn đề: sinh viên đọc tài liệu tiếng Anh, vốn từ chuyên ngành hạn chế, câu dài.
- Người dùng mục tiêu: sinh viên năm 2–3 kỹ thuật/công nghệ/khoa học.
- Kịch bản sử dụng: đăng ký/đăng nhập → tự upload PDF → đọc có hỗ trợ thích ứng → quiz → dashboard.
- Phạm vi MVP và những phần ngoài phạm vi (§15 của plan).

## 2. Giải pháp & kiến trúc hệ thống
- Kiến trúc: React + TypeScript + Vite (frontend) · FastAPI + SQLAlchemy + Alembic (backend) · PostgreSQL · Docker Compose.
- Auth email + mật khẩu (JWT access ngắn hạn + refresh cookie httpOnly); cách ly dữ liệu theo `owner_id`.
- Pipeline nạp: validate → lưu → PyMuPDF extract → detect cột → tách đoạn/câu (page_no/bbox) → chấm `intrinsic_score` → sinh nội dung (Gemini + fallback CPU) → kiểm tra trích dẫn → `ready`.
- Luồng thích ứng: đọc → sự kiện hành vi → chấm điểm → popup → hỗ trợ → quiz → dashboard.
- Ba mức độ khó: nội tại (máy) / quan sát được (hành vi) / người đọc xác nhận.

## 3. Dữ liệu & phương pháp
- Eval set: giữ 8 tài liệu arXiv một cột (open access) + nhãn độ khó 3 mức (~400 đoạn).
- Nhãn người **không vào DB runtime**; lưu ở `data/labels/*.csv` cho script đánh giá.
- Tập tóm tắt tham chiếu và nhãn thuật ngữ dùng cho đánh giá chất lượng sinh nội dung (nếu có).

## 4. Đánh giá & kết quả (gọn)
- **Kiểm thử chức năng**: E2E Playwright cho luồng login → upload → đọc → quiz → dashboard.
- **Độ khó**: precision/recall/F1-macro trên eval set 8 tài liệu (script `scripts/eval_f1.py`); mục tiêu F1-macro ≥ 0,65 (D-05).
- **Usability nhanh**: 3–5 người; SUS (mục tiêu ≥ 70), tỉ lệ hoàn thành (≥ 80%), thời gian, số lỗi.
- **Popup**: precision + số đoạn kích hoạt popup trên dữ liệu phiên.
- **Nội dung sinh**: kiểm tra trích dẫn hợp lệ, độ chính xác tóm tắt/diễn giải (chấm nhanh).
- **Demo**: tài liệu thứ 9 chưa gán nhãn vẫn chấm điểm + popup + hỗ trợ được.

## 5. Đạo đức, hạn chế, hướng phát triển
- Đồng ý tham gia, ẩn danh, lưu cục bộ, xoá dữ liệu thô; không rò dữ liệu chéo người dùng.
- Hạn chế: mẫu nhỏ, preprint một cột, đọc thầm không thao tác bị bỏ sót, không đo recall popup, hạn mức sinh nội dung/ngày.
- Hướng phát triển: OCR bản scan, chia sẻ tài liệu, Celery thay `BackgroundTasks`, mở rộng eval.

## Tài liệu tham khảo

## Phụ lục
- Bảng nhãn mẫu, biên bản thí nghiệm (`docs/EXPERIMENT_LOG_TEMPLATE.md`), bảng chỉ số chi tiết.
