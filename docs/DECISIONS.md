# Nhật ký quyết định (Decision Log)

> Trạng thái: **ĐÃ CHỐT** ngày 2026-11-10. Thay đổi phải có PR + lý do.
> Liên quan: `plan/product-web-app.md`, `docs/ASSIGNMENT.md`, `docs/BOOTSTRAP_TASKS.md`, `docs/CONTRACTS/`.

| ID | Quyết định | Chi tiết | Lý do |
|---|---|---|---|
| **D-01** | Hạn mức Gemini | **25 batch/ngày/user** (≈200 đoạn, lô 8 đoạn), reset theo `ai_generation_reset_at` (UTC). Vượt → **fallback CPU + log**, không chặn người đọc. Config: `AI_DAILY_CALL_LIMIT`, `AI_DAILY_PARAGRAPH_LIMIT`. | Kiểm soát chi phí, vẫn đủ cho demo/đọc thật |
| **D-02** | Corpus công khai | **MVP không seed** tài liệu công khai. `visibility` mặc định `private`; enum `public` giữ chỗ nhưng chưa có endpoint/seed. 8 tài liệu eval chỉ nằm offline ở `data/labels/`, **không vào DB runtime**. | Tránh lẫn dữ liệu eval với dữ liệu người dùng; giảm scope |
| **D-03** | Quên mật khẩu / xác thực email | **Ngoài phạm vi MVP**. Không làm. | Không cần cho luồng demo; giảm phụ thuộc email |
| **D-04** | Lưu/xoá PDF | Giữ file tới khi **owner xoá document**; xoá → DB cascade + `unlink` file. **Không TTL tự động**. Admin chỉ xem metadata, không xem nội dung file. | Quyền kiểm soát dữ liệu thuộc về người dùng |
| **D-05** | Ngưỡng đạt eval | **F1-macro ≥ 0.65** trên 2 tài liệu test; usability **3–5 người**, **SUS ≥ 70**, task completion **≥ 80%**. Không đạt → ghi là hạn chế trong báo cáo, **không chặn demo**. | Có mốc "đủ" rõ ràng cho đồ án |
| **D-06** | Người chốt hợp đồng | **TV1 (A) chủ trì** chốt contract; mỗi workstream review phần mình và comment xác nhận trong PR. | Một đầu mối, tránh sửa chéo |
| **D-07** | Giới hạn upload | Tối đa **`MAX_PAGES`=100** (vượt → 422); scan/encrypted bị từ chối **đồng bộ ở upload** (422), không đẩy sang job nền. | Khớp tiêu chí nghiệm thu tuần 2 |
| **D-08** | Batch sự kiện | **Atomic**: sai 1 event → 422, không ghi event nào. | Nhất quán dữ liệu hành vi |
| **D-09** | Sở hữu Reader | **D sở hữu Reader end-to-end**; C cung cấp SDK/engine; B cung cấp đoạn/trang; A cung cấp API/auth. | Tránh đùn đẩy giữa C và D |
| **D-10** | Admin | Chỉ API tối giản (`/api/admin/jobs`, `/api/admin/users`), **không UI**. | Giảm scope |
