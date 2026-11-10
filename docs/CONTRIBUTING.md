# Quy ước làm việc

## Nhánh

- `main` — luôn chạy được, chỉ merge qua PR.
- Mã công việc theo workstream: **A1..A9, B1..B8, C1..C8, D1..D9** (xem `docs/ASSIGNMENT.md`).
- `feature/<mã-công-việc>-<mô-tả>` — ví dụ `feature/B3-pymupdf-extract`, `feature/D4-reader-pdf`.
- `fix/<mã>-<mô-tả>` — sửa lỗi, ví dụ `fix/A3-ownership-404`.
- `docs/<mô-tả>` — tài liệu.

## Commit

Cú pháp: `type(scope): mô tả ngắn`

- `feat` — thêm chức năng
- `fix` — sửa lỗi
- `docs` — tài liệu
- `test` — kiểm thử
- `chore` — cấu hình/hạ tầng
- `refactor` — tái cấu trúc

Ví dụ: `feat(B3): tách đoạn bằng PyMuPDF`, `chore(A5): thêm docker-compose PostgreSQL`.

## Pull request

- Tiêu đề theo commit convention; mô tả nêu **mã công việc** (A1…D9), **kết quả bàn giao**, cách kiểm tra.
- Bắt buộc: CI xanh, ít nhất 1 người review, không commit file `.env`/dữ liệu lớn.
- Dùng `.github/pull_request_template.md`.

## Định nghĩa hoàn thành

Một việc chỉ được đánh dấu xong khi:
1. Có **kết quả bàn giao** kiểm tra được (theo kế hoạch).
2. Test/lint liên quan chạy xanh.
3. Đã cập nhật tài liệu nếu thay đổi hành vi.

## Môi trường

- Không commit `.venv/`, `node_modules/`, `dist/`, `.env`, `data/raw/*.pdf`.
- Cấu hình cục bộ copy từ `.env.example`.
