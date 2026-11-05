# Quy ước làm việc

## Nhánh

- `main` — luôn chạy được, chỉ merge qua PR.
- `feature/<mã-công-việc>-<mô-tả>` — ví dụ `feature/T1.2-pymupdf-extract`.
- `fix/<mã>-<mô-tả>` — sửa lỗi.
- `docs/<mô-tả>` — tài liệu.

## Commit

Cú pháp: `type(scope): mô tả ngắn`

- `feat` — thêm chức năng
- `fix` — sửa lỗi
- `docs` — tài liệu
- `test` — kiểm thử
- `chore` — cấu hình/hạ tầng
- `refactor` — tái cấu trúc

Ví dụ: `feat(WP1): tách đoạn bằng PyMuPDF`, `chore(WP0): thêm docker-compose PostgreSQL`.

## Pull request

- Tiêu đề theo commit convention; mô tả nêu **mã công việc** (T…), **kết quả bàn giao**, cách kiểm tra.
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
