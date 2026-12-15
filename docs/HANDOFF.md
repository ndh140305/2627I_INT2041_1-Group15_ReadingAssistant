# Bàn giao dự án — Trợ lý đọc hiểu (Nhóm 15)

> Cập nhật: **2026-12-15**. Viết cho người nhận tiếp để hoàn thành
> `plan/product-web-app.md` (plan hiện hành). `plan/Ke hoach trien khai chi tiet.md` đã bị
> thay thế, chỉ dùng tham khảo.

## 0. Đọc trong 2 phút

- **App đã chạy đủ luồng:** đăng ký → upload PDF → đọc (PDF + văn bản tô màu theo độ khó) →
  popup hỗ trợ → tóm tắt/diễn giải → quiz 2 vòng → dashboard. Backend 257 test, frontend
  24 test, e2e Playwright đều xanh.
- **Phần chưa xong là đánh giá cuối khoá:** model độ khó mới đạt macro-F1 **0,44** (ngưỡng
  0,65), chưa có lớp dễ (VOA), chưa có usability test, báo cáo mới có khung.
- **Nhãn người và ngữ liệu VOA đã có trong git** (mục 6); chỉ 8 PDF arXiv phải tải lại.
- Nhánh làm việc chính là **`bao`**; nó đang chờ gộp vào `main` qua
  [PR #1](https://github.com/ndh140305/2627I_INT2041_1-Group15_ReadingAssistant/pull/1).

## 1. Trạng thái repo

| | |
|---|---|
| Nhánh chính đang phát triển | `bao` = `5dc26fc`, đã push, khớp `origin/bao` |
| `main` | cũ, chưa có code triển khai; PR #1 (bao → main) đang mở, CI 3/3 xanh ở lần đọc gần nhất |
| `binh` | **giữ trên GitHub, không gộp** (quyết định của nhóm) |
| `feature/merge-impl` | đã gộp vào `bao` (7b935df) |
| Các nhánh `feature/*`, `fix/*`, `chore/*` ở máy TV2 | đều đã gộp vào `bao`; không cần nữa |

Tài liệu chuẩn (khi mâu thuẫn, theo thứ tự này): `docs/DECISIONS.md` →
`docs/CONTRACTS/*.md` + `docs/DATA_CONTRACT.md` → `plan/product-web-app.md` →
`plan/difficulty-subsystem.md` → `docs/ASSIGNMENT.md`.

**Lưu ý:** cột trạng thái trong `docs/ASSIGNMENT.md` vẫn ghi ⬜ cho mọi task, **không phản
ánh thực tế**. Dùng mục 3–4 của file này.

## 2. Chạy và kiểm tra

Chi tiết: `README.md` và `docs/LOCAL_DEPLOY.md`. Cách nhanh nhất trên Windows, không cần
Docker hay Postgres cài sẵn (Postgres nhúng qua `pgserver`):

```powershell
cd backend
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt pgserver
.venv\Scripts\python -X utf8 scripts\dev_serve.py --embedded --port 8000
```

```powershell
cd frontend
npm ci
npm run dev -- --port 5173 --strictPort
```

Mở http://localhost:5173 (Vite chuyển `/api` sang :8000). Mỗi tài khoản mới tự nhận 5 tài
liệu demo (`data/seed/`).

- **Gemini:** không có `backend/.env` thì Gemini tắt, nội dung sinh bằng fallback CPU. Đặt
  `GEMINI_API_KEY` (và tuỳ chọn `GEMINI_MODEL`) trong `backend/.env` để bật.
- **Model độ khó:** cần `torch` (CPU) + `transformers`; lần đầu tải
  `microsoft/deberta-v3-xsmall` từ Hugging Face. Thiếu thì app tự rơi về tầng Fog.
- **Debug:** thêm `?debug=1` vào URL trang đọc để xem điểm tín hiệu, ngưỡng, popup.

Kiểm tra trước khi báo xong một việc:

```powershell
cd backend
.venv\Scripts\python tests\_run_tests.py -o addopts="" -p no:warnings
.venv\Scripts\ruff check .
.venv\Scripts\black --check .
```

```powershell
cd frontend
npm run lint; npm test; npm run build; npx playwright test
```

- `tests/_run_tests.py` tự dựng Postgres nhúng cho test; `pytest` trần cần
  `TEST_DATABASE_URL`.
- Test tạo file trong `data/uploads/`; xoá thư mục đó sau khi chạy (đã gitignore nhưng
  làm bẩn máy). **Đừng** xoá nó khi server dev đang giữ tài liệu đã upload: DB sẽ trỏ tới
  file không còn ("Không tìm thấy file").
- Chạy script Python có tiếng Việt trên Windows: thêm `-X utf8`.

## 3. Đã xong (đã kiểm trên app thật 2026-12-15)

| Workstream | Đã có |
|---|---|
| A — Nền tảng | auth (JWT + refresh cookie, rotate, reuse detection), ownership 404, documents API, rate limit, docker-compose, CI (Postgres service, migration up/down/up), e2e |
| B — Ingest | validate upload (magic bytes, size, scan/encrypted, `MAX_PAGES`), PyMuPDF extract, lọc header/footer, tách đoạn/câu kèm `page_no`/`bbox`, phát hiện 2 cột theo tài liệu (D-37), heading in đậm thành đoạn riêng, `is_prose` (D-36), job `queued→processing→ready` + reaper |
| B6 — Độ khó | DeBERTa đóng băng + 6 đặc trưng → LR (D-23); tầng Fog dự phòng (D-39); §4g; model **v3 train trên nhãn người** (`backend/scripts/train_difficulty.py`) |
| C — Thích ứng | event SDK, dwell/baseline, chấm điểm, ngưỡng 3–8 chỉnh theo phản hồi, 1 popup/đoạn (chỉ đoạn văn xuôi), quiz 2 vòng, dashboard API (chỉ đếm đoạn văn xuôi) |
| D — Nội dung & UI | Gemini + fallback, kiểm tra trích dẫn, quota, cache; Reader (PDF + text), Support panel, nút "Hỗ trợ đoạn này", quiz UI (Enter để nộp), dashboard, profile, overlay `?debug=1` |
| Demo | 5 tài liệu demo tự cấp cho mọi user (D-38), bundle dựng bằng model v3 |
| Dữ liệu nhãn | script xuất file gán nhãn (`backend/scripts/export_label_sheet.py`), rubric nháp (`docs/labels_rubric.md`), 186 đoạn arXiv đã gán (TV2) |

## 4. Việc còn lại để hoàn thành plan (theo thứ tự ưu tiên)

### 4.1 Tải lại 8 PDF arXiv

Theo link trong `data/sources.md` vào `data/raw/` (mục 6). Chỉ cần khi xuất thêm file gán
nhãn từ PDF; train và chấm F1 dùng được ngay với file nhãn trong git.

### 4.2 Đủ dữ liệu nhãn (B8, D-17/D-26/D-31) — chặn nghiệm thu

Hiện có **186 đoạn arXiv** có nhãn (train: dễ 29 / vừa 28 / khó 83; test doc04+doc05: 8 / 6 /
32). Mục tiêu 400 đoạn, có lớp dễ.

1. **Thêm VOA:** 45 bài VOA Learning English (public domain, D-31) đã thu về
   `data/raw_easy/` (~200 đoạn, đã reflow) bằng `backend/scripts/collect_voa.py`. Cần:
   - ghi nguồn VOA vào `data/sources.md` (URL, license, split);
   - mở rộng `export_label_sheet.py` nhận thêm `*.txt` trong `data/raw_easy` (mã
     `voaNN:pNNN`; `backend/scripts/sample_for_labeling.py` đã có code đọc `.txt` để tham khảo),
     xuất một file gán **riêng** để không đụng nhãn đã có;
   - chọn vài bài VOA vào test để test có đủ 3 mức (D-30: chia theo tài liệu).
2. **Gán nhãn** các đoạn mới theo `docs/labels_rubric.md`.
3. **Chốt file nhãn cuối** `data/labels/labels_human.csv` (CI đọc đúng tên này). Quyết định
   cần nhóm chốt trước — mục 5.
4. **Đóng băng extractor** trong lúc gán: `paragraph_id` là số thứ tự đoạn do
   `extract.py`/`segment.py` sinh; sửa hai file này làm lệch id. `paragraphs_eval.jsonl` có
   `text_sha1` để phát hiện.

### 4.3 Train lại và chấm F1 (B6/B8) — chặn nghiệm thu

```powershell
cd backend
.venv\Scripts\python -X utf8 scripts\train_difficulty.py --labels ..\data\labels\labels_human.csv
.venv\Scripts\python -X utf8 scripts\eval_f1.py --labels ..\data\labels\labels_human.csv
.venv\Scripts\python -X utf8 scripts\build_seed_bundle.py
```

- `train_difficulty.py` chỉ fit trên `split=train`, chọn tham số bằng CV bỏ-một-tài-liệu
  trên train, ghi `data/calibration/model.joblib` + `difficulty_v1.json` (kèm sha256 file
  nhãn). **Không** chỉnh tham số theo kết quả test.
- Sau khi đổi model phải dựng lại bundle demo (lệnh thứ ba) rồi commit `data/seed/`.
- Số hiện tại (labels_TV2, test 46 đoạn):

  | Model | macro-F1 test |
  |---|---|
  | v3 (nhãn TV2) | **0,438**, CI 95% [0,263; 0,580] |
  | v2 cũ (OneStop + nhãn LLM) | 0,304 |
  | Gunning Fog | 0,439 |
  | Luôn đoán "khó" | 0,274 |

  Không đạt 0,65 thì ghi là hạn chế, **không chặn demo** (D-05); không sửa nhãn để kéo F1.

### 4.4 Cổng F1 trong CI (B8)

`.github/workflows/ci.yml` chỉ chạy `eval_f1.py` khi có `data/labels/labels_human.csv` (hiện
bỏ qua với cảnh báo). Để chạy được:

- file nhãn cuối phải có cột `text` (CI không có PDF vì `data/raw/*.pdf` bị gitignore) —
  vướng license arXiv (mục 5);
- `model.joblib` đã nằm trong repo; CI cần torch + weights DeBERTa, nếu không sẽ chấm bằng
  Fog và đỏ.

### 4.5 Đánh giá & báo cáo (D9, tuần 6) — chặn nghiệm thu

- **Usability 3–5 người:** SUS (mục tiêu ≥ 70), tỉ lệ hoàn thành ≥ 80%, thời gian, số lỗi
  (D-05). Chưa làm.
- **Báo cáo:** khung ở `docs/REPORT_OUTLINE.md`. Cần đưa vào: bảng F1 ở 4.3 + ma trận nhầm
  lẫn + F1 từng tài liệu test; hạn chế (mục 5); số liệu usability.
- **Demo tài liệu thứ 9** chưa gán nhãn: upload một PDF mới, chứng minh vẫn chấm điểm +
  popup (plan §13 kịch bản 6).

### 4.6 Việc phụ

- **e2e (A9):** `frontend/e2e/flow.spec.ts` chưa có bước làm quiz; plan yêu cầu login →
  upload → đọc → **quiz** → dashboard.
- **Docker (A5):** chưa kiểm `docker compose up` đủ stack có torch trong đợt này.
- **Plan §13 kịch bản 12:** trạng thái job `cancelled` gần như không quan sát được (xoá tài
  liệu đang `processing`).
- **`bbox.parts`:** extractor ghi bbox từng mảnh khi đoạn vắt qua trang/cột, nhưng
  `docs/DATA_CONTRACT.md` chưa mô tả và Reader chưa vẽ.
- **`is_prose` còn để lọt** danh mục tham khảo và bảng bị dàn thành chữ (thấy ở trang phụ
  lục). Rubric đã có luật: để trống nhãn.
- **`test-4.pdf`** (ResNet, CVPR 2016) chỉ có license "IEEE/CVF open access"; nên thay bằng
  tài liệu CC BY.
- **Tài liệu lệch thực tế:** `docs/ASSIGNMENT.md` (trạng thái), `docs/BOOTSTRAP_TASKS.md`
  B0.5 và `data/labels/HUONG_DAN_GAN_NHAN.md` (vẫn mô tả 2 người gán + họp đối chiếu),
  `README.md` mục tính năng.
- **Cảnh báo `OptimizeWarning: Unknown solver options: iprint`** khi train: lệch phiên bản
  scipy/sklearn, vô hại (script train đã tắt).

## 5. Quyết định nhóm còn treo

| Việc | Tình trạng | Cần chốt |
|---|---|---|
| Số người gán nhãn | Nhóm từng chốt "chỉ TV2"; sau đó có thêm `labels_TV3.csv`. Bản nháp **D-40** (cuối `docs/labels_rubric.md`) vẫn ghi "1 người" và "gán lại 10%" — gán lại đã bị bỏ | Ghi quyết định cuối vào `docs/DECISIONS.md` (ID trống tiếp theo là **D-40**; D-14 đã có chủ) và sửa B0.5 |
| `labels_TV3.csv` | Được tạo từ **bản sao** `labels_TV2.csv` rồi sửa 28 nhãn (cùng thứ tự dòng, 190/210 ghi chú giống hệt) → **không độc lập**. Kappa 0,731 với TV2 chỉ là "TV3 rà soát TV2", không phải kappa giữa 2 người | Báo cáo mô tả đúng như vậy, hoặc cho TV3 gán lại từ file trống |
| Nhãn cuối | TV2 hay gộp TV2 + TV3 (`backend/scripts/label_agreement.py merge`, hiện viết cho quy trình 2 người có đối chiếu) | Chốt rồi tạo `labels_human.csv` |
| Văn bản arXiv trong git | `labels_*.csv` và `paragraphs_eval.jsonl` (đã commit, repo private) chứa nguyên văn ~8 trang mỗi bài; license chỉ "arXiv perpetual", không phải CC BY | Giữ repo private, hoặc bỏ cột `text` trước khi công khai |
| Hạn chế phải ghi trong báo cáo (D-22) | không có kappa 2 người độc lập; không có lần gán lại; ít nhãn; test ít đoạn dễ | — |

## 6. Dữ liệu nhãn và ngữ liệu

Từ commit bàn giao, các file dưới đây **đã nằm trong git** (repo private). Chỉ PDF arXiv
vẫn bị gitignore.

| Đường dẫn | Nội dung | Ghi chú |
|---|---|---|
| `data/labels/labels_TV2.csv` | **nhãn người duy nhất**, 210 dòng (186 có nhãn) | mất là không lấy lại được; đừng ghi đè |
| `data/labels/labels_TV3.csv` | bản rà soát của TV3 (mục 5) | |
| `data/labels/paragraphs_eval.jsonl` | mọi đoạn 8 trang đầu + `text_sha1` | sinh lại: `export_label_sheet.py --max-pages 8` (seed 2026); **đừng** dùng `--overwrite` khi đã có nhãn |
| `data/raw_easy/` | 45 bài VOA đã reflow + `voa_manifest.csv` (public domain) | thu lại: `collect_voa.py` (mạng, `--delay` 2 s) |
| `backend/scripts/collect_voa.py`, `backend/tests/test_voa.py` | script thu VOA + 8 test | |
| `data/raw/doc01…doc08_*.pdf` | 8 PDF arXiv — **không** trong git | tải lại theo link + SHA-256 trong `data/sources.md` (cần cho `export_label_sheet.py`, không cần cho train/eval vì file nhãn đã có cột `text`) |

Các file nhãn chứa nguyên văn bài arXiv (license "arXiv perpetual", không phải CC BY). Giữ
repo ở chế độ private; nếu công khai repo thì phải bỏ cột `text` khỏi lịch sử trước.

## 7. Bẫy kỹ thuật đã gặp

- **Excel và CSV nhãn:** file ghi UTF-8 có BOM; khi lưu chọn **CSV UTF-8**. Script đọc bằng
  `utf-8-sig` (đọc bằng `utf-8` thì cột đầu thành `﻿paragraph_id` và mất hết id — lỗi
  này đã sửa trong `eval_f1.py`).
- **Tài liệu demo của user cũ** không tự cập nhật khi dựng lại bundle (seed idempotent theo
  `source`); muốn thấy bản mới thì xoá tài liệu demo trong Thư viện rồi tải lại.
- **Reader mở lại cùng phiên** trong 2 giờ (sessionStorage `ra.session.<docId>`); test hành
  vi cần tab mới hoặc xoá sessionStorage.
- **Popup** cần dwell đủ lâu (mốc 1 / 1,5 / 2,5 / 3,5 lần thời gian đọc dự kiến, 230 wpm) và
  điểm ≥ ngưỡng (mặc định 4); dùng `?debug=1` để xem.
- **Hai request đồng thời** cùng sinh nội dung/quiz cho một đoạn đã được xử lý (backend
  savepoint + frontend `lib/inflight.ts`); đừng bỏ một trong hai.
- **Model độ khó** nạp một lần mỗi process (`difficulty_model._state`); đổi
  `model.joblib` phải khởi động lại backend.
- `.claude/launch.json` và `CLAUDE.local.md` là cấu hình riêng của máy TV2, không commit.

## 8. Quy ước

- Nhánh `feature/<mã task>-<mô-tả>` hoặc `fix/<mã>-…`, commit `feat(B6): …` / `fix(D5): …`
  (`docs/CONTRIBUTING.md`). Gộp vào `bao`, rồi PR `bao → main`.
- File dùng chung (`app/{main,config,models,db}.py`, `app/api/*`, `app/schemas/*`,
  `app/core/*`, `alembic/versions/*`, `tests/conftest.py`, `requirements.txt`,
  `.env.example`, `docker-compose.yml`, `.github/*`, `docs/CONTRACTS/*`,
  `docs/DATA_CONTRACT.md`): sửa trong commit riêng để TV1 review.
- Không gộp `binh`. Không đưa nhãn người vào DB runtime (D-02). Không dùng nhãn LLM làm
  nhãn vàng.
