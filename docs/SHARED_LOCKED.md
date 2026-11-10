# Những điểm chung đã chốt (SHARED LOCKED)

> Dùng chung cho cả nhóm. **Không sửa khi giao việc**; mọi thay đổi phải PR + báo nhóm.
> Task, DoD, tuần, người làm nằm ở `docs/ASSIGNMENT.md`.

## 1. Quyết định sản phẩm
Xem đầy đủ `docs/DECISIONS.md` (D-01..D-10). Tóm tắt:
- **D-01** Quota Gemini: 25 batch (≈200 đoạn)/ngày/user; vượt → fallback + log.
- **D-02** MVP không seed corpus công khai; `visibility` mặc định `private`.
- **D-03** Không làm quên mật khẩu / xác thực email.
- **D-04** Giữ PDF tới khi owner xoá; xoá → cascade DB + unlink file.
- **D-05** Eval: F1-macro ≥ 0.65, usability 3–5 người, SUS ≥ 70, completion ≥ 80%.
- **D-06** TV1 (A) chủ trì chốt contract.
- **D-07** `MAX_PAGES=100` (vượt → 422); scan/encrypted từ chối **đồng bộ ở upload**.
- **D-08** Batch event **atomic** (sai 1 → 422, không ghi gì).
- **D-09** D sở hữu Reader end-to-end.
- **D-10** Admin chỉ API tối giản, không UI.

## 2. Hợp đồng kỹ thuật
- Schema DB: `docs/DATA_CONTRACT.md` (v3) + `docs/schema.md|dbml|sql`.
- Event: `docs/CONTRACTS/events.md`.
- Content/quiz: `docs/CONTRACTS/content.md`.
- API v1: `docs/CONTRACTS/api.md`.
- Config/version: `docs/CONTRACTS/config.md`.
- Bootstrap còn lại: `docs/BOOTSTRAP_TASKS.md`.

## 3. Cấu trúc file & quyền sở hữu
Xem `docs/PROJECT_STRUCTURE.md` (cây file, task → file tác động, file dùng chung).

## 4. Ranh giới tích hợp
- **Reader end-to-end: D sở hữu** (PDF + text + popup + support + quiz UI). C cung cấp event SDK/engine; B cung cấp đoạn/câu/page/bbox; A cung cấp API/route/auth.
- **Quiz:** C = luật 2 vòng; D = UI.
- **Dashboard:** C = API tổng hợp; D = UI.
- **Nội dung sinh:** D sinh; B cung cấp điểm khó; C tiêu thụ để chấm tín hiệu.

## 5. Nguyên tắc phối hợp
- Mỗi workstream có **một người dẫn dắt**, chịu Definition of Done.
- **Contract chốt trước khi code song song** (schema/API/event/content).
- Mọi endpoint mới phải có **test ownership**: user A không đọc được dữ liệu user B.
- Sửa **file dùng chung** → PR nhỏ + owner review.
- Không đẩy việc lệch chuyên môn chỉ để cân số ngày công.
- Khi trễ: ưu tiên giữ luồng **upload → đọc → hỗ trợ**, cắt admin/OCR trước.

## 6. Trạng thái code
- **Không giả định task nào đã xong.** Mọi task A1–D9 bắt đầu ở trạng thái ⬜.
- Trạng thái thực tế của repo do A kiểm tra và cập nhật lại tại thời điểm giao việc.
