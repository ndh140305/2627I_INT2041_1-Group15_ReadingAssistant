# Khung báo cáo — Trợ lý đọc hiểu tài liệu học thuật

## 1. Mở đầu / Bài toán / Người dùng
- Vấn đề: sinh viên đọc tài liệu tiếng Anh, vốn từ chuyên ngành hạn chế, câu dài.
- Người dùng mục tiêu: sinh viên năm 2–3 kỹ thuật/công nghệ/khoa học.
- Kịch bản sử dụng và phạm vi MVP.

## 2. Giải pháp & kiến trúc hệ thống
- Kiến trúc: React + FastAPI + PostgreSQL; pipeline nạp tài liệu.
- Mô hình 3 loại độ khó: nội tại / quan sát được / do người đọc xác nhận.
- Sơ đồ luồng: đọc → sự kiện → chấm điểm → popup → hỗ trợ → quiz → dashboard.

## 3. Dữ liệu & phương pháp gán nhãn
- Kho 8 tài liệu một cột (arXiv, open access), ~400 đoạn.
- Rubric 3 mức, 2 người gán độc lập, Cohen's kappa ≥ 0,6.
- Chia train 6 / test 2 theo tài liệu; nhãn thuật ngữ ~100; tập tóm tắt tham chiếu ~20.

## 4. Đánh giá & kết quả
- Kiểm thử chức năng toàn luồng.
- Usability 5–10 người × 2 phiên (adaptive/non-adaptive), SUS, tỉ lệ hoàn thành, thời gian, lỗi.
- Độ khó: precision/recall/F1 theo mức + macro-F1, bootstrap CI.
- Popup: precision + số đoạn có popup.
- Nội dung sinh: độ chính xác 3 mức + kappa; ROUGE trên tập tham chiếu.
- Cá nhân hóa: so sánh phiên 1 vs 2; Wilcoxon (thăm dò).

## 5. Đạo đức, hạn chế, hướng phát triển
- Đồng ý tham gia, ẩn danh, lưu cục bộ, xóa dữ liệu thô.
- Hạn chế: mẫu nhỏ, preprint một cột, đọc thầm không thao tác bị bỏ sót, không đo recall popup.

## Tài liệu tham khảo
## Phụ lục
- Bảng nhãn mẫu, biên bản thí nghiệm, bảng chỉ số chi tiết.
