# Kịch bản demo — Trợ lý đọc hiểu thích ứng (Nhóm 15)

Thời lượng: **8–10 phút**. Kịch bản viết theo nhánh `bao` (model độ khó v3 trên nhãn người,
extractor mới có tách tiêu đề/header-footer, popup chỉ cho đoạn văn xuôi).

## 0. Chuẩn bị (trước khi lên trình bày)

```bash
# đang ở nhánh bao
cd backend
.venv\Scripts\python.exe scripts\dev_serve.py --embedded
# terminal khác
cd frontend
npm run dev
```

- Mở **http://localhost:5173** → chuẩn bị sẵn một tab tab **Hồ sơ** và một tab **Tài liệu**.
- Kiểm tra nhanh `http://127.0.0.1:8000/api/health` phải trả `difficulty_backend: deberta+lr`.
- Nếu máy chưa có account: để dành thao tác đăng ký cho phần mở đầu (mục 1).
- Nếu muốn demo popup nhanh: mở tab **Hồ sơ**, hạ `Ngưỡng thích ứng` xuống **3** và lưu
  (mục 4 cũng có cách không cần đổi ngưỡng).

## 1. Đăng ký & thư viện có sẵn 5 tài liệu (1 phút)

1. Mở `/register`, điền tên/email/mật khẩu → **Tạo tài khoản**.
2. Vào **Thư viện** — nói: *"Tài khoản mới nhận ngay 5 tài liệu demo, không cần upload hay chờ
   xử lý. Đây là 5 PDF khác với dữ liệu huấn luyện, phủ mức dễ/khó và cả 2 bố cục."*

| Tài liệu | Dùng để demo |
|---|---|
| **Test 1 — Solar System** (Simple English) | nhiều đoạn **dễ**, chữ đơn giản |
| **Test 2 — Photosynthesis** (Wikipedia) | nhiều đoạn **khó**, có sơ đồ |
| **Test 3 — Attention Is All You Need** | đoạn **công thức**, tiêu đề/mục lục bị lọc |
| **Test 4 — Deep Residual Learning** (CVPR) | **2 cột**, hình + bảng, bbox tô màu |
| **Test 5 — BERT** (NAACL) | **2 cột**, nhiều bảng |

3. Chỉ vào nút **Đọc** (bấm mở **Test 4**): nói *"PDF render bằng react-pdf, bên phải là từng
   đoạn đã tách; đoạn nào không phải văn xuôi (tiêu đề, tác giả, bảng) được gắn nhãn
   'không phải văn xuôi' và không tô màu."*
4. Chỉ vào badge độ khó (`Vừa · 0.50`, `Khó · …`), màu nền đoạn và viền tô tương ứng.

## 2. Upload PDF của riêng mình (1–1.5 phút)

1. Quay lại **Thư viện** → kéo một PDF thật vào ô **Kéo–thả PDF** → **Tải lên** (có thể đặt tiêu đề).
2. Mở trang **Tiến trình** (hoặc danh sách tài liệu) để thấy các chặng:
   `extract → segment → difficulty → generate → ready`, phần trăm tăng dần.
3. Nói: *"Ingest chạy nền; nếu tắt trang vẫn xong. Đoạn nào trượt bộ lọc văn xuôi bị loại,
   đoạn văn xuôi được chấm độ khó bằng DeBERTa đóng băng + 6 đặc trưng, hiển thị `model_used`."*
4. Tuỳ chọn: upload một PDF scan (ảnh) → bị từ chối ngay 422 "không có lớp văn bản".

## 3. Đọc có tô màu và hỗ trợ có trích dẫn (1.5 phút)

1. Mở **Test 2** (hoặc Test 4) → cuộn tới một đoạn tô màu **Khó/Vừa**.
2. Bấm vào đoạn → bấm nút **Hỗ trợ đoạn này** trên thanh công cụ.
3. Trong **Support panel**:
   - Bước **Tóm tắt đoạn** → nói *"1–2 câu tiếng Việt, có trích dẫn câu nguồn."*
   - Bấm **Diễn giải đơn giản hơn →** → *"viết lại dễ hiểu, vẫn kèm câu nguồn."*
   - Bấm **Thuật ngữ** → hiện `Thuật ngữ: …`.
   - Bấm vào một **trích dẫn** → trang PDF nhảy tới đoạn/câu đó (nếu trích dẫn hợp lệ).
   - Bấm **Hữu ích / Chưa rõ** → phản hồi được lưu.
4. Nói: *"Nội dung lấy từ Gemini khi có mạng, không có thì fallback CPU (TextRank + template);
   mọi trích dẫn được kiểm tra bằng độ tương đồng với câu nguồn, sai là bị ẩn."*
5. Đóng support panel → **Quiz mở tiếp** (mục 5).

> Nếu Gemini chậm/không có mạng: chờ vài giây, bảng sẽ hiện nội dung fallback; nếu quá lâu,
> bấm đóng rồi mở lại.

## 4. Điểm nhấn: popup thích ứng (2 phút)

Đây là phần dễ "không thấy gì" nếu đọc bình thường — giải thích trước khi làm:

> *"Điểm kích hoạt = mốc thời gian dừng đọc so với tốc độ đọc của bạn + tín hiệu hành vi
> khó khăn + 2×độ khó văn bản. Ngưỡng mặc định 4. Đọc đúng tốc độ bình thường thì điểm
> ~1–3 nên chưa bật — có chủ đích để không làm phiền."*

**Cách dễ thấy nhất (không cần đổi ngưỡng):**

1. Mở một tài liệu và cuộn sao cho **một đoạn văn xuôi nằm giữa khung** (đừng để nửa trên nửa dưới).
2. Trong cùng đoạn đó, bôi đen **hai đoạn chữ khác nhau** (mỗi lần bôi đen +1 điểm "reselect";
   trần 2 — lưu ý bôi đen lại đúng đoạn chữ cũ sẽ không được tính).
3. Giữ nguyên không cuộn ~**1–2 giây** (hệ thống chấm lại mỗi giây khi đoạn đang hiển thị ≥30%).
4. Popup **"Đoạn này có vẻ khó. Bạn cần hỗ trợ?"** hiện lên.
5. Bấm **Có** → mở support panel cho đoạn đó, **và ngưỡng tự giảm 1** (4 → 3). Nói:
   *"Lần sau hệ thống nhạy hơn với bạn. Ngược lại bấm Không thì ngưỡng +1."*
   - Có thể mở **Hồ sơ** chỉ slider `Ngưỡng thích ứng` đã thành 3 (đã lưu server).

**Nếu muốn demo theo kiểu "đọc chậm tự nhiên":**

- Hồ sơ → hạ ngưỡng xuống **3**, lưu.
- Quay lại đoạn, **giữ một đoạn văn xuôi trong khung ~38–60 giây** (baseline với một đoạn
  ~100 từ ở 230 wpm là ~26s; cần ≥1.5× baseline = ~38s). Popup sẽ hiện trong lúc đang đọc,
  không cần cuộn đi.

**Tuỳ chọn kỹ thuật:** thêm `?debug=1` vào URL Reader để bật overlay góc dưới: hiện `score`,
`dwell×ratio`, lý do tín hiệu, ngưỡng, `sẽ mở popup / dưới ngưỡng`, số event đang chờ gửi.

**Các tín hiệu hành vi được tính (để trả lời câu hỏi):**

| Tín hiệu | Cách kích hoạt | Điểm |
|---|---|---|
| Dừng lâu | ≥1.0× / 1.5× / 2.5× / 3.5× baseline | +1 / +2 / +3 / +4 |
| Bôi đen (khác chữ) | mỗi lần | +1, trần +2 |
| Quay lại đoạn | cuộn đi rồi cuộn lại | +0.75/lần, trần +1.5 |
| Rời tab khi đang đọc | chuyển tab rồi quay lại | +0.75/lần, trần +1.5 |
| Tăng cỡ chữ (A+) | nút A+ | +0.5/lần, trần +1 |
| Độ khó văn bản | `intrinsic_score` từ ingest | +2 × score |
| Bỏ dở | (contract có, UI chưa phát) | +1 |

Ghi chú: mỗi đoạn chỉ bật popup **1 lần** cho tới khi reload trang; mỗi lúc chỉ 1 popup.

## 5. Quiz 2 vòng (1.5 phút)

1. Sau khi đóng support panel, **Quiz** mở ra: *"Kiểm tra hiểu bài – vòng 1"*.
2. Trả lời **sai** (điền từ còn thiếu hoặc chọn matching) → **Nộp**:
   - hiện *"Chưa đúng"* + **câu nguồn** để đối chiếu;
   - hiện nút **"Vòng 2"** (cùng đoạn, câu hỏi khác).
3. Bấm **Vòng 2**, trả lời đúng → hiện *"Chính xác!"* và *"Đã hoàn tất 2 vòng cho đoạn này."*
4. Nói: *"Đúng một phần ở câu matching vẫn được ghi `partial_score`; mỗi câu chỉ nộp được một
   lần (nộp lại trả 422) nên không brute-force được."*

## 6. Dashboard (1 phút)

1. Mở **Dashboard** → chọn phiên vừa đọc ở ô **Chọn phiên đọc**.
2. Chỉ 4 thẻ: **Đoạn đã đọc** (đoạn văn xuôi có sự kiện hiển thị ≥50%, trên tổng đoạn văn xuôi),
   **Tỷ lệ đúng** (quiz vòng cuối), **Thuật ngữ đã tra** (số đoạn khác nhau đã tra thuật ngữ),
   **Đoạn chưa nắm** (số đoạn có quiz vòng cuối trả lời sai).
3. Tuỳ chọn mở **Hồ sơ** → **Lịch sử phiên** thấy session_no, nhãn `Adaptive`/`Thường`, ngưỡng.

## 7. Chốt & câu hỏi thường gặp

- **"Hệ thống tự học không?"** — Không. Thích ứng = điểm theo hành vi + người dùng tự phản hồi
  popup để điều chỉnh ngưỡng; độ khó văn bản là model tĩnh (có thể luyện lại).
- **"Vì sao đọc bình thường không thấy popup?"** — Đúng thiết kế: cần chậm hơn baseline rõ rệt
  hoặc tín hiệu khó khăn; ngưỡng 4 mặc định khá "kín", hạ ở Hồ sơ để nhạy hơn.
- **"Độ chính xác model?"** — model v3 train trên nhãn người TV2 (140 đoạn), CV leave-one-doc
  macro-F1 0.478; model v2 (LLM-consensus) 0.690 trên 52 đoạn test. Nhãn người 2 người gán đủ
  còn là việc chưa xong.
- **"PDF scan / bảng / 2 cột?"** — scan bị từ chối 422; bảng/công thức không bị tô màu; PDF 2 cột
  đọc đúng thứ tự cột, kèm ảnh/bảng minh hoạ.
- **"Sao bấm Có rồi mà đoạn này không hiện lại?"** — 1 lần/đoạn; reload trang để demo lại.

## 8. Nếu trục trặc

| Hiện tượng | Xử lý nhanh |
|---|---|
| API không lên | `dev_serve.py --embedded` có thể bị timeout lần đầu do pgserver khởi động; chạy lại lần 2. Kiểm tra `http://127.0.0.1:8000/api/health`. |
| Popup không hiện | Đoạn phải nằm trong khung (≥50%), tab đang hiện, cửa sổ focus. Bôi đen 2 đoạn chữ khác nhau rồi chờ 1–2 giây. |
| Support/Quiz trống | Có thể đoạn không phải văn xuôi (xanh/xám nhãn) — chọn đoạn có badge màu. |
| Nội dung chờ lâu | Đang gọi Gemini (có thể timeout rồi fallback); chờ hoặc đóng/mở lại. |
| Muốn demo lại từ đầu | Dùng tab ẩn danh hoặc đăng ký account mới — 5 tài liệu demo được tạo lại tự động. |
