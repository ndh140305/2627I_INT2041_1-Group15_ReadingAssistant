# Kế hoạch triển khai chi tiết

> ⚠️ **ĐÃ THAY THẾ**: kế hoạch triển khai hiện hành là `product-web-app.md` (web sản phẩm: đăng nhập + tự upload PDF).
> File này giữ lại làm **tham chiếu học thuật** (corpus, rubric gán nhãn, khung báo cáo, lịch sử đồ án).

**Đề tài:** Trợ lý đọc hiểu tài liệu học thuật tiếng Anh cho sinh viên — Nhóm 15

## Giả định và nguyên tắc bóc tách

- Nhóm 4 thành viên, vai trò theo bảng phân công trong tài liệu đăng ký đề tài.
- **1 ngày công ≈ 6 giờ làm việc tập trung.** Mọi công việc dưới đây đều ≤ 1 ngày công; việc nào vượt thì tách tiếp. Ngoại lệ: T10.2 gồm 3 buổi chạy thí nghiệm, được tách thành 3 lần 1 ngày công và không đếm là một việc đơn.
- Các việc đánh dấu **(×2 người)** là hai người làm độc lập song song (gán nhãn, chấm điểm); thời gian lịch không cộng dồn nhưng khối lượng người thì có.
- Việc có nhiều người phụ trách nhưng không ghi (×2) là làm chung, chia nhau trong cùng ngày công.
- **Thời lượng mục tiêu: 6 tuần** (quỹ 120 person-days, dùng 88,25 ≈ 74%). Kế hoạch vẫn giữ **thứ tự phụ thuộc** giữa các WP; lịch tuần cụ thể ở mục “Lịch 6 tuần” cuối tài liệu, có thể dời mốc nếu lịch học phần thay đổi.
- Ký hiệu: **TV1** giao diện/log/DB; **TV2** độ khó/gán nhãn/chỉ số; **TV3** hành vi/thích ứng/cá nhân hóa; **TV4** sinh nội dung/dashboard/usability.

## Chốt công nghệ & nguồn dữ liệu

### Công nghệ — đã chốt theo tài liệu đăng ký

| Thành phần | Chốt | Ghi chú |
|---|---|---|
| Frontend | React + TypeScript + Vite, react-pdf | react-pdf chỉ mở song song trang gốc để đối chiếu |
| Backend | Python + FastAPI | |
| CSDL | PostgreSQL (docker-compose cục bộ) | lưu log, hồ sơ, nội dung sinh |
| Trích PDF | PyMuPDF | |
| NLP | spaCy | tách câu/từ/POS |
| Độ khó | textstat (Flesch-Kincaid, Gunning Fog), wordfreq, SUBTLEX-US, Academic Word List | tổ hợp chuẩn hóa 0–1 |
| Sinh nội dung | Gemini API (chính) + fallback CPU: sumy/TextRank (tóm tắt), spaCy template (câu hỏi), từ điển (giải thích) | |
| So sánh (không bắt buộc) | facebook/bart-large-cnn | chỉ khi có GPU |
| Chỉ số đánh giá | scikit-learn (precision/recall/F1, Cohen's kappa), bootstrap CI, rouge-score | |
| Môi trường | venv + ruff/black; Node + eslint/prettier; CI | |

### Còn để mở — phải chốt trước khi code

| Hạng mục | Trạng thái | Đề xuất chốt |
|---|---|---|
| Phiên bản Gemini model + API key/quota | ⬜ chưa | chốt 1 model (vd dòng flash), 1 key dự phòng, ghi hạn mức/ngày |
| spaCy model | ⬜ chưa | `en_core_web_sm` (đủ tách câu, nhẹ CPU) |
| Ghim phiên bản thư viện | ⬜ chưa | pin trong `requirements.txt` / `package.json` |
| **Danh sách 8 tài liệu cụ thể** | ✅ đã có `data/sources.md` (8 PDF trong `data/raw/`) | còn xác nhận license trên trang abs |
| **Chia train/test 6/2** | 🟡 tạm 6/2 (doc04, doc05 = test) | cân bằng lại theo nhãn độ khó sau WP3 |

### Nguồn dữ liệu

| Loại | Quy mô | Trạng thái |
|---|---|---|
| Văn bản gốc | 8 bài arXiv tiếng Anh **một cột**, open access | ✅ đã tải (xem `data/sources.md`) |
| Nhãn độ khó | ~400 đoạn, 2 người gán độc lập, kappa ≥ 0,6, chia theo tài liệu | ✅ quy trình chốt, ⬜ danh sách tài liệu chưa |
| Nhãn thuật ngữ | ~100 thuật ngữ, 2 người gán khó/không khó | ✅ quy trình chốt |
| Tập tóm tắt tham chiếu | ~20 đoạn, 2 người kiểm tra | ✅ quy trình chốt |
| Câu hỏi đánh giá cố định | 2 bộ (adaptive/non-adaptive), cân bằng độ khó | ✅ quy trình chốt |
| Người tham gia | 5–10 sinh viên × 2 phiên, counterbalance | ✅ quy trình chốt, ⬜ chưa tuyển |

**Tiêu chí chọn nguồn:** open access, **một cột** (ưu tiên sách/giáo trình/preprint; loại IEEE/ACM vì thường 2 cột), có metadata rõ. Kho 8 tài liệu + giấy phép phải nằm trong `data/sources.md` và được chốt ở T1.1 trước khi bắt đầu gán nhãn.

**Tiêu chuẩn file nguồn (bắt buộc):**
- **Định dạng:** PDF gốc **có text layer** (trích được bằng PyMuPDF, không cần OCR). Không dùng bản scan ảnh, không dùng DOCX/HTML làm nguồn chính.
- **Bố cục:** đúng **một cột**; không sidebar/cột phụ; header–footer chỉ nên là số trang (dễ lọc). Nếu dò thấy ≥2 cột thì loại (T1.3).
- **Ngôn ngữ:** tiếng Anh học thuật, văn bản liền mạch, đoạn rõ ràng; **ít bảng/hình/công thức** (phần không trích được thì ghi chú và bỏ, không tính vào corpus).
- **Độ dài:** ~5–15 trang hoặc **40–60 đoạn/file**; 8 file ≈ 400 đoạn để đủ gán nhãn.
- **Chất lượng text:** font chuẩn, không watermark, không ligature/ký tự lạ; câu trích ra đúng thứ tự (kiểm tra ở T1.2 và T1.6).
- **Metadata bắt buộc:** tiêu đề, tác giả, năm, DOI/URL, giấy phép (CC BY/BY-SA/BY-NC), số cột, nhãn **train/test**.
- **Lưu trữ:** `data/raw/docNN_<nguồn>_<slug>.pdf` + `data/sources.md` + SHA-256.
- **Kiểm tra nhanh:** trích thử trang 1 — có >0 ký tự, thứ tự câu đúng, không lẫn cột; đạt mới đưa vào corpus.

## Bảng ánh xạ 5 giai đoạn → nhóm công việc

| Giai đoạn | Nhóm công việc |
|---|---|
| GĐ1 — Chuẩn bị | WP0, WP1 (một phần) |
| GĐ2 — Nạp và phân tích | WP1, WP2, WP3 |
| GĐ3 — Hành vi và thích ứng | WP4 |
| GĐ4 — Sinh nội dung | WP5, WP6, WP7 |
| GĐ5 — Đánh giá và báo cáo | WP8, WP9, WP10, WP11 |

## WP0 — Khởi tạo dự án & hạ tầng

**Mục tiêu:** Có repo chạy được, môi trường, DB và CI sẵn sàng để cả nhóm làm song song.

**Định nghĩa hoàn thành (WP):** Clone repo và làm theo README là chạy được frontend + backend + PostgreSQL; CI xanh.

| Mã | Công việc | Kết quả bàn giao | Ngày công | Phụ trách | Phụ thuộc |
|---|---|---|---:|---|---|
| T0.1 | Khởi tạo repo, cấu trúc monorepo (frontend/, backend/, docs/, data/), README, .gitignore | Repo khung + README | 0,5 | TV1 | — |
| T0.2 | Thiết lập môi trường Python (venv, requirements, ruff/black) và Node (Vite, eslint/prettier) | Môi trường chạy được | 0,5 | TV1 | T0.1 |
| T0.3 | docker-compose PostgreSQL cục bộ + script khởi tạo DB | DB chạy bằng docker-compose | 0,5 | TV1 | T0.1 |
| T0.4 | Thiết kế & tạo schema DB (documents, paragraphs, sentences, sessions, events, learners, suggestions, quizzes, logs) + migration | Schema + migration | 1 | TV1 | T0.3 |
| T0.5 | Thiết lập CI (lint + unit test backend/frontend) | Pipeline CI | 0,5 | TV1 | T0.2 |
| T0.6 | Quy ước nhánh/commit/PR template + bảng phân công | Tài liệu quy ước | 0,25 | TV1 | T0.1 |
| T0.7 | Dựng khung báo cáo (outline) + template biên bản thí nghiệm | Khung báo cáo + template | 0,5 | TV4 | — |

_Tổng ước lượng WP (không tính việc dự phòng): **3,75 ngày công**._

## WP1 — Nạp & tiền xử lý tài liệu

**Mục tiêu:** Chuyển 8 tài liệu một cột thành danh sách đoạn/câu chuẩn, có vị trí để tô sáng và ghi log.

**Định nghĩa hoàn thành (WP):** Cả 8 tài liệu nạp được vào DB; tách đoạn/câu đã được kiểm tra thủ công và chốt corpus.

| Mã | Công việc | Kết quả bàn giao | Ngày công | Phụ trách | Phụ thuộc |
|---|---|---|---:|---|---|
| T1.1 | Thu thập 8 tài liệu một cột (open access) + metadata, kiểm tra bản quyền; **chốt danh sách + chia train 6/test 2** | Bộ 8 tài liệu + metadata + `data/sources.md` (danh sách, giấy phép, train/test) | 0,5 | TV2 | — |
| T1.2 | Script PyMuPDF trích text theo trang + chuẩn hóa unicode, gộp dòng | Script trích text | 1 | TV2 | T1.1 |
| T1.3 | Phát hiện bố cục nhiều cột, đánh dấu tài liệu ngoài phạm vi | Module phát hiện cột | 1 | TV2 | T1.2 |
| T1.4 | Tách đoạn (paragraph segmentation) và xuất danh sách đoạn | Module tách đoạn | 1 | TV2 | T1.2 |
| T1.5 | Tách câu bằng spaCy + mapping câu→offset ký tự trong đoạn | Danh sách câu + offset | 0,5 | TV2 | T1.4 |
| T1.6 | Kiểm tra thủ công chất lượng tách đoạn/câu trên 1 tài liệu, ghi danh sách lỗi | Biên bản lỗi tách đoạn | 0,5 | TV1 | T1.5 |
| T1.7 | Sửa lỗi tách đoạn theo danh sách, chạy lại toàn bộ corpus | Module đã sửa + corpus | 1 | TV2 | T1.6 |
| T1.8 | Nạp kết quả vào PostgreSQL + API trả tài liệu đã tách đoạn | API đọc tài liệu | 1 | TV1, TV2 (làm chung) | T0.4,T1.7 |
| T1.9 | Kiểm thử thủ công trên cả 8 tài liệu, chốt corpus | Xác nhận corpus | 0,5 | TV2 | T1.8 |

_Tổng ước lượng WP (không tính việc dự phòng): **7 ngày công**._

## WP2 — Chấm độ khó nội tại

**Mục tiêu:** Tính được điểm khó nội tại 0–1 cho từng đoạn và cắt thành 3 mức theo ngưỡng chọn trên tập huấn luyện.

**Định nghĩa hoàn thành (WP):** Bộ chấm điểm có unit test; hai ngưỡng cắt được chọn và ghi lại; API trả mức khó cho đoạn.

| Mã | Công việc | Kết quả bàn giao | Ngày công | Phụ trách | Phụ thuộc |
|---|---|---|---:|---|---|
| T2.1 | Tích hợp textstat (Flesch-Kincaid, Gunning Fog) theo đoạn | Điểm chỉ số đọc | 0,5 | TV2 | T1.8 |
| T2.2 | Tính wordfreq/SUBTLEX + tỉ lệ từ ngoài Academic Word List | Đặc trưng từ vựng | 1 | TV2 | T1.8 |
| T2.3 | Thiết kế công thức tổ hợp + chuẩn hóa 0–1 | Công thức chấm điểm | 1 | TV2 | T2.1,T2.2 |
| T2.4 | Unit test bộ chấm điểm với các đoạn mẫu | Bộ unit test | 0,5 | TV2 | T2.3 |
| T2.5 | Chọn 2 ngưỡng cắt 3 mức trên 6 tài liệu huấn luyện (grid search) + ghi kết quả | Ngưỡng + báo cáo chọn | 1 | TV2 | T2.4 |
| T2.6 | Cấu hình tô sáng đoạn theo mức + API xếp hạng đoạn khó | API xếp hạng + cấu hình | 0,5 | TV1, TV2 (làm chung) | T2.5 |

_Tổng ước lượng WP (không tính việc dự phòng): **4,5 ngày công**._

## WP3 — Gán nhãn độ khó & đo đồng thuận

**Mục tiêu:** Có tập nhãn độ khó 3 mức cho ~400 đoạn, kappa ≥ 0,6, chia train/test theo tài liệu.

**Định nghĩa hoàn thành (WP):** File nhãn cuối + báo cáo kappa; chia 6 tài liệu train và 2 tài liệu test.

| Mã | Công việc | Kết quả bàn giao | Ngày công | Phụ trách | Phụ thuộc |
|---|---|---|---:|---|---|
| T3.1 | Thiết kế rubric 3 mức + quy tắc biên | Rubric gán nhãn | 0,5 | TV2 | T2.2 |
| T3.2 | Pilot rubric trên 1 tài liệu nhỏ, hiệu chỉnh rubric | Rubric v1 + biên bản | 0,75 | TV2, TV3 (×2 người, độc lập) | T3.1 |
| T3.3 | Gán nhãn độc lập đợt 1: 4 tài liệu (~200 đoạn) | Nhãn đợt 1 (mỗi người) | 1 | TV2, TV3 (×2 người, độc lập) | T3.2 |
| T3.4 | Gán nhãn độc lập đợt 2: 4 tài liệu còn lại (~200 đoạn) | Nhãn đợt 2 (mỗi người) | 1 | TV2, TV3 (×2 người, độc lập) | T3.3 |
| T3.5 | Tính Cohen's kappa toàn bộ + báo cáo | Báo cáo kappa | 0,5 | TV2 | T3.4 |
| T3.6 | Họp adjudication các đoạn bất đồng, chốt nhãn | Biên bản + nhãn thống nhất | 1 | TV2, TV3 (×2 người, độc lập) | T3.5 |
| T3.7 | Nếu kappa < 0,6: chỉnh rubric và gán lại (dự phòng) | Nhãn sau khi gán lại | 1 (dự phòng) | TV2, TV3 (×2 người, độc lập) | T3.6 |
| T3.8 | Chốt nhãn cuối, chia train 6 / test 2, lưu file nhãn | File nhãn train/test | 0,5 | TV2 | T3.6, T3.7 (nếu kích hoạt) |

_Tổng ước lượng WP (không tính việc dự phòng): **5,25 ngày công**._

## WP4 — Phát hiện dấu hiệu khó hiểu & phản hồi thích ứng

**Mục tiêu:** Thu log hành vi đọc, chấm điểm theo trọng số, kích hoạt pop-up và khối hỗ trợ đúng luật, cá nhân hóa ngưỡng.

**Định nghĩa hoàn thành (WP):** Luồng đọc→sự kiện→chấm điểm→popup→hỗ trợ chạy end-to-end; unit test scoring và hàng đợi ngắt mạch.

| Mã | Công việc | Kết quả bàn giao | Ngày công | Phụ trách | Phụ thuộc |
|---|---|---|---:|---|---|
| T4.1 | Thiết kế schema sự kiện + định nghĩa các loại tín hiệu | Tài liệu schema sự kiện | 0,5 | TV3 | T0.4 |
| T4.2 | Frontend logging: scroll, visibility (IntersectionObserver), focus/blur, tab visibility, selection, font-size/zoom | SDK ghi log | 1 | TV1 | T4.1 |
| T4.3 | Backend endpoint nhận batch sự kiện + validate | API sự kiện | 1 | TV1 | T4.1 |
| T4.4 | Tính thời gian nền theo số từ + trung vị tốc độ người đọc (clamp 120–350 wpm) | Module thời gian nền | 1 | TV3 | T4.3 |
| T4.5 | Dwell detection (mốc 1,5x/3x) + lọc nhiễu (ẩn tab/focus/activity/cắt 4x) | Module dừng lâu | 1 | TV3 | T4.4 |
| T4.6 | Cài tín hiệu còn lại + trọng số (rời khung nhìn/tab, chọn lại từ, đọc lại, cỡ chữ, bỏ dở) | Bộ chấm điểm tín hiệu | 1 | TV3 | T4.5 |
| T4.7 | Ngưỡng mặc định 4, dải 3–8, cập nhật theo pop-up | Module ngưỡng | 0,5 | TV3 | T4.6 |
| T4.8 | Unit test scoring với log tổng hợp (kịch bản khó/dễ/nhiễu) | Bộ unit test scoring | 1 | TV3 | T4.7 |
| T4.9 | Hàng đợi ngắt mạch (điểm cao nhất, 1 lần/đoạn, không đồng thời) | Module hàng đợi | 1 | TV3 | T4.8 |
| T4.10 | UI pop-up xác nhận (có/không/bỏ qua) + ghi phản hồi | UI pop-up | 1 | TV1 | T4.9 |
| T4.11 | UI khối hỗ trợ 2 bước (tóm tắt → diễn giải đơn giản hơn) trong cùng khối | UI khối hỗ trợ | 1 | TV1 | T4.10 |
| T4.12 | Luồng phản hồi: “không khó” chặn gợi ý + nâng ngưỡng; “khó” hạ ngưỡng | Logic phản hồi | 1 | TV3 | T4.10 |
| T4.13 | Lưu/cập nhật hồ sơ người học theo phiên | Module hồ sơ | 1 | TV3 | T4.12 |
| T4.14 | Chế độ đối chứng tắt thích ứng (feature flag: không popup, không gợi ý tự động) | Feature flag | 0,5 | TV4 | T4.9 |
| T4.15 | Kiểm thử tích hợp đọc→sự kiện→popup→hỗ trợ | Biên bản kiểm thử | 1 | TV1, TV3 (làm chung) | T4.11,T4.13 |

_Tổng ước lượng WP (không tính việc dự phòng): **13,5 ngày công**._

## WP5 — Sinh nội dung: tóm tắt, giải thích thuật ngữ, câu hỏi

**Mục tiêu:** Sinh nội dung có trích dẫn và kiểm chứng được, có cache và phương án dự phòng CPU khi offline.

**Định nghĩa hoàn thành (WP):** Gemini + fallback chạy được; module kiểm tra trích dẫn có unit test; nội dung lưu theo đoạn.

| Mã | Công việc | Kết quả bàn giao | Ngày công | Phụ trách | Phụ thuộc |
|---|---|---|---:|---|---|
| T5.1 | Thiết kế prompt templates (tóm tắt, giải thích, câu hỏi; kèm yêu cầu trích dẫn) | Bộ prompt | 1 | TV4 | — |
| T5.2 | Tích hợp Gemini client (retry, rate limit, xử lý lỗi) | Module Gemini | 1 | TV4 | T5.1 |
| T5.3 | Pipeline sinh nội dung lúc nạp + lưu PostgreSQL theo đoạn | Pipeline sinh | 0,5 | TV4 | T5.2,T0.4,T1.8 |
| T5.4 | Cache theo đoạn + sinh theo lô | Module cache | 1 | TV4 | T5.3 |
| T5.5 | Module kiểm tra trích dẫn (chuẩn hóa khoảng trắng/dấu/unicode/gạch nối + similarity threshold) | Module kiểm tra trích dẫn | 1 | TV4 | T5.3 |
| T5.6 | Kiểm tra “nội dung chính phải có trong câu nguồn” + xử lý không hợp lệ (sinh lại 1 lần, ẩn, log) | Quy tắc kiểm chứng | 1 | TV4 | T5.5 |
| T5.7 | Fallback tóm tắt sumy/TextRank trên CPU | Module tóm tắt CPU | 0,5 | TV2 | T5.4 |
| T5.8 | Fallback sinh câu hỏi điền khuyết (spaCy + AWL), đáp án lấy từ câu nguồn | Module sinh câu hỏi CPU | 1 | TV2 | T5.6 |
| T5.9 | Fallback giải thích thuật ngữ bằng từ điển khi offline | Module giải thích offline | 0,5 | TV1 | T5.6 |
| T5.10 | Sinh trước toàn bộ thuật ngữ khó của corpus + lưu | Kho giải thích trước | 0,5 | TV4 | T5.4,T2.2 |
| T5.11 | Unit test kiểm tra trích dẫn (đúng/sai) và fallback offline | Bộ unit test sinh nội dung | 1 | TV2, TV4 (làm chung) | T5.7,T5.8,T5.9 |

_Tổng ước lượng WP (không tính việc dự phòng): **9 ngày công**._

## WP6 — Kiểm tra mức độ hiểu (Quiz)

**Mục tiêu:** Quiz 3 dạng câu hỏi, tối đa 2 vòng, hiển thị nguồn khi sai và ghi nhận đoạn chưa nắm được.

**Định nghĩa hoàn thành (WP):** Luồng quiz chạy đúng luật 2 vòng; dữ liệu lưu đúng; hiển thị nguyên văn câu nguồn khi sai.

| Mã | Công việc | Kết quả bàn giao | Ngày công | Phụ trách | Phụ thuộc |
|---|---|---|---:|---|---|
| T6.1 | Thiết kế 3 dạng câu hỏi + schema lưu | Schema quiz | 0,5 | TV4 | T5.1 |
| T6.2 | UI làm quiz + hiển thị đáp án/nguồn khi sai | UI quiz | 1 | TV1 | T6.1 |
| T6.3 | Logic 2 vòng (đổi dạng nếu sai hết; giữ dạng + hỏi lại nếu đúng một phần; dừng sau 2 vòng) | Module logic quiz | 1 | TV4 | T6.2 |
| T6.4 | Nhận diện “đã đánh dấu”/“xem xong khối hỗ trợ” + trigger quiz đúng thời điểm | Module trigger quiz | 1 | TV4 | T6.2,T4.11 |
| T6.5 | Ghi “đoạn chưa nắm được” + hiển thị nguyên văn câu nguồn | Module ghi nhận | 0,5 | TV4 | T6.3 |
| T6.6 | Kiểm thử luồng quiz end-to-end | Biên bản kiểm thử quiz | 0,5 | TV1, TV4 (làm chung) | T6.5 |

_Tổng ước lượng WP (không tính việc dự phòng): **4,5 ngày công**._

## WP7 — Dashboard & hồ sơ người học

**Mục tiêu:** Hiển thị tiến độ đọc hiểu và hồ sơ người đọc theo dữ liệu thực.

**Định nghĩa hoàn thành (WP):** Dashboard có đủ 4 chỉ số yêu cầu; xử lý được trạng thái rỗng.

| Mã | Công việc | Kết quả bàn giao | Ngày công | Phụ trách | Phụ thuộc |
|---|---|---|---:|---|---|
| T7.1 | API tổng hợp (đoạn đã đọc, tỉ lệ đúng theo đoạn, thuật ngữ đã tra, đoạn chưa nắm) | API dashboard | 1 | TV1 | T4.13,T6.5 |
| T7.2 | UI dashboard | UI dashboard | 1 | TV1 | T7.1 |
| T7.3 | Hiển thị hồ sơ + ngưỡng hiện tại + lịch sử phiên | UI hồ sơ | 0,5 | TV1 | T7.1 |
| T7.4 | Kiểm thử trạng thái rỗng/không đủ dữ liệu | Biên bản kiểm thử dashboard | 0,5 | TV1, TV4 (làm chung) | T7.2,T7.3 |

_Tổng ước lượng WP (không tính việc dự phòng): **3 ngày công**._

## WP8 — Kiểm thử chức năng & ổn định

**Mục tiêu:** Toàn bộ luồng chạy ổn định, kể cả offline và các trường hợp biên.

**Định nghĩa hoàn thành (WP):** Checklist kiểm thử hoàn tất; lỗi nghiêm trọng đã sửa; chế độ offline chạy được.

| Mã | Công việc | Kết quả bàn giao | Ngày công | Phụ trách | Phụ thuộc |
|---|---|---|---:|---|---|
| T8.1 | Checklist kiểm thử chức năng toàn luồng | Checklist kiểm thử | 0,5 | TV1 | T6.6,T7.4 |
| T8.2 | Kiểm thử toàn luồng đọc→…→dashboard | Biên bản kiểm thử | 1 | TV1 | T8.1 |
| T8.3 | Kiểm thử chế độ offline (fallback) | Biên bản kiểm thử offline | 1 | TV1 | T5.11,T8.1 |
| T8.4 | Kiểm thử biên (PDF 2 cột, file lỗi, mất mạng, hết quota) | Biên bản kiểm thử biên | 1 | TV1 | T8.2 |
| T8.5 | Sửa lỗi + regression test | Bản vá + test hồi quy | 1 | TV1, TV2, TV3, TV4 (làm chung) | T8.4 |

_Tổng ước lượng WP (không tính việc dự phòng): **4,5 ngày công**._

## WP9 — Chuẩn bị đánh giá

**Mục tiêu:** Chuẩn bị đủ bộ câu hỏi cố định, kịch bản, tập tham chiếu và người tham gia.

**Định nghĩa hoàn thành (WP):** Bộ công cụ đánh giá hoàn chỉnh; lịch 5–10 người × 2 phiên đã chốt.

| Mã | Công việc | Kết quả bàn giao | Ngày công | Phụ trách | Phụ thuộc |
|---|---|---|---:|---|---|
| T9.1 | Soạn bộ câu hỏi cố định cho 2 bộ tài liệu (adaptive/non-adaptive), cân bằng độ khó | Bộ câu hỏi cố định | 1 | TV4 | T3.8 |
| T9.2 | Soạn kịch bản usability + form đồng ý + SUS + Likert | Bộ công cụ usability | 1 | TV3 | — |
| T9.3 | Tạo tập tóm tắt tham chiếu ~20 đoạn (viết + 2 người kiểm tra) | Tập tóm tắt tham chiếu | 1 | TV4, TV2 (×2 người, độc lập) | T5.4 |
| T9.4 | Tạo tập con ~100 thuật ngữ gán nhãn khó/không khó (2 người độc lập) | Nhãn thuật ngữ | 1 | TV2, TV3 (×2 người, độc lập) | T3.1 |
| T9.5 | Script log/đo thời gian, số lỗi, số lần trợ giúp | Script đo | 0,5 | TV1 | T7.1 |
| T9.6 | Tuyển 5–10 sinh viên + lên lịch 2 phiên/người, counterbalance | Danh sách + lịch | 1 | TV4 | T9.2 |

_Tổng ước lượng WP (không tính việc dự phòng): **5,5 ngày công**._

## WP10 — Chạy đánh giá & phân tích kết quả

**Mục tiêu:** Thu đủ dữ liệu và tính các chỉ số đã cam kết.

**Định nghĩa hoàn thành (WP):** Bảng/hình kết quả đầy đủ: SUS, tỉ lệ đúng, precision/recall/F1, precision popup, ROUGE, so sánh cặp.

| Mã | Công việc | Kết quả bàn giao | Ngày công | Phụ trách | Phụ thuộc |
|---|---|---|---:|---|---|
| T10.1 | Pilot 1 người + sửa quy trình | Biên bản pilot | 1 | TV4 | T9.6 |
| T10.2 | Chạy các buổi usability (2–3 người/buổi, mỗi buổi 1 ngày công) | Dữ liệu phiên | 3 (3 buổi × 1, tách riêng) | TV4, TV3 (cùng chạy buổi) | T10.1 |
| T10.3 | Nhập & làm sạch dữ liệu phiên | Dữ liệu sạch | 1 | TV4 | T10.2 |
| T10.4 | Tính SUS, tỉ lệ hoàn thành, thời gian, số lỗi, Likert | Bảng chỉ số usability | 1 | TV3 | T10.3 |
| T10.5 | Tính precision/recall/F1 trên test + bootstrap CI (cần chạy bộ chấm điểm trên tập test) | Bảng chỉ số phân loại | 1 | TV2 | T3.8,T2.6 |
| T10.6 | Tính precision popup + số đoạn popup | Bảng precision phát hiện | 0,5 | TV3 | T4.8,T10.3 |
| T10.7 | Chấm độ chính xác nội dung sinh (2 người, 3 mức) + kappa | Bảng chấm nội dung | 1 | TV2, TV4 (×2 người, độc lập) | T5.11 |
| T10.8 | Tính ROUGE giữa 2 phương án tóm tắt trên tập tham chiếu | Bảng ROUGE | 0,5 | TV4 | T9.3 |
| T10.9 | Phân tích adaptive vs non-adaptive theo cặp + Wilcoxon | Bảng so sánh cặp | 1 | TV3 | T10.4 |
| T10.10 | Phân tích cá nhân hóa (so sánh phiên 1 vs 2) | Bảng cá nhân hóa | 0,5 | TV3 | T10.4 |
| T10.11 | Tổng hợp bảng/hình kết quả | Bộ bảng/hình kết quả | 1 | TV4 | T10.5,T10.6,T10.7,T10.8,T10.9,T10.10 |

_Tổng ước lượng WP (không tính việc dự phòng): **11,5 ngày công**._

## WP11 — Báo cáo, demo & bàn giao

**Mục tiêu:** Hoàn thiện báo cáo, slide, demo chạy được và đóng gói mã nguồn.

**Định nghĩa hoàn thành (WP):** Báo cáo + slide hoàn chỉnh; demo chạy ổn trên máy trình diễn; repo có tag release.

| Mã | Công việc | Kết quả bàn giao | Ngày công | Phụ trách | Phụ thuộc |
|---|---|---|---:|---|---|
| T11.1 | Viết Mở đầu/Bài toán/Người dùng | Phần 1 báo cáo | 0,5 | TV1 | — |
| T11.2 | Viết Giải pháp & kiến trúc hệ thống (kèm sơ đồ) | Phần 2 báo cáo | 0,75 | TV3 | T4.15 |
| T11.3 | Viết Dữ liệu & phương pháp gán nhãn | Phần 3 báo cáo | 0,5 | TV2 | T3.8 |
| T11.4 | Viết Đánh giá & kết quả | Phần 4 báo cáo | 0,75 | TV3 | T10.5,T10.6,T10.7,T10.8,T10.9,T10.10 |
| T11.5 | Viết Đạo đức, hạn chế, hướng phát triển | Phần 5 báo cáo | 0,5 | TV1 | T11.1 |
| T11.6 | Rà soát, định dạng, tài liệu tham khảo | Bản báo cáo hoàn chỉnh | 1 | TV1, TV2, TV3, TV4 (làm chung) | T11.1,T11.2,T11.3,T11.4,T11.5 |
| T11.7 | Slide demo + kịch bản thuyết trình | Bộ slide + kịch bản | 1 | TV1 | T10.11 |
| T11.8 | Tập dượt demo + kiểm tra môi trường trình diễn | Biên bản tập dượt | 1 | TV1, TV2, TV3, TV4 (làm chung) | T11.7 |
| T11.9 | Đóng gói mã nguồn, README hướng dẫn chạy, tag release | Bản phát hành | 0,5 | TV1 | T8.5 |

_Tổng ước lượng WP (không tính việc dự phòng): **6,5 ngày công**._

## Tổng hợp khối lượng theo nhóm công việc

| Nhóm | Nội dung | Ngày công (theo việc) |
|---|---|---:|
| WP0 | Khởi tạo dự án & hạ tầng | 3,75 |
| WP1 | Nạp & tiền xử lý tài liệu | 7 |
| WP2 | Chấm độ khó nội tại | 4,5 |
| WP3 | Gán nhãn độ khó & đo đồng thuận | 5,25 |
| WP4 | Phát hiện dấu hiệu khó hiểu & phản hồi thích ứng | 13,5 |
| WP5 | Sinh nội dung: tóm tắt, giải thích thuật ngữ, câu hỏi | 9 |
| WP6 | Kiểm tra mức độ hiểu (Quiz) | 4,5 |
| WP7 | Dashboard & hồ sơ người học | 3 |
| WP8 | Kiểm thử chức năng & ổn định | 4,5 |
| WP9 | Chuẩn bị đánh giá | 5,5 |
| WP10 | Chạy đánh giá & phân tích kết quả | 11,5 |
| WP11 | Báo cáo, demo & bàn giao | 6,5 |
| **Tổng** |  | **78,5** |

> **Lưu ý quan trọng về con số tổng:** 78,5 đếm mỗi việc “×2 người, độc lập” đúng **một lần**. Khối lượng người thực tế (person-days) là **88,25**, vì ở các việc T3.2, T3.3, T3.4, T3.6, T9.3, T9.4, T10.2, T10.7 mỗi người trong cặp đều làm đủ thời lượng. Dùng **88,25** để kiểm tra tải và tính khả thi, không dùng 78,5.

## Tổng hợp tải theo thành viên (ước lượng ngày công)

| Thành viên | Vai trò chính | Ngày công ước lượng |
|---|---|---:|
| TV1 | Giao diện, log, DB, kiểm thử | 20,75 |
| TV2 | Độ khó, gán nhãn, chỉ số, fallback NLP | 22,75 |
| TV3 | Hành vi, thích ứng, cá nhân hóa | 22,5 |
| TV4 | Sinh nội dung, đánh giá, usability | 22,25 |

> Đây là **person-days** thực tế cho từng người (đã tính đủ cho cả hai người ở các việc ×2), tổng **88,25**. Với 4 người × 6 tuần (30 ngày/người = **120 person-days**), tải trung bình ≈ **22,1 ngày công/người** ≈ **22,1 giờ/tuần** ở 6 giờ/ngày — dùng ~74% quỹ công, còn ~32 ngày đệm.
>
> **Chia lại theo chuyên môn** (thay bản cân bằng cơ học cũ): T5.7–T5.8 (fallback tóm tắt/câu hỏi, cần NLP) trả về TV2; T10.8 (ROUGE, thuộc khối đánh giá) trả về TV4; T1.6 (QA tách đoạn, thuộc khối kiểm thử) chuyển sang TV1; T5.9 (giải thích offline bằng từ điển) và T7.1–T7.3 (API/UI dashboard) giữ ở TV1. Kết quả: TV1 20,75 · TV2 22,75 · TV3 22,5 · TV4 22,25 — lệch tối đa 2,0 ngày, đổi lại mỗi người làm đúng chuyên môn (không còn đẩy NLP/thống kê sang người làm UI).

## Đường găng (critical path)

Sau WP1 có **hai nhánh chạy song song**, hội tụ ở WP8/WP9:

- **Nhánh dữ liệu:** WP0 → WP1 → WP2 → WP3 (nhãn + ngưỡng độ khó), TV2 dẫn.
- **Nhánh sản phẩm:** WP0 → WP1 → WP4 → WP5 → WP6 → WP7, TV1/TV3/TV4 dẫn.
- **Hội tụ:** (nhánh dữ liệu + nhánh sản phẩm) → WP8 → WP9 → WP10 → WP11.

Đường găng thật là **nhánh dài hơn**, không phải chuỗi WP0→…→WP11. Hai đoạn quyết định là **WP4** (13,5 ngày công, chuỗi phụ thuộc T4.4→T4.9) và **WP3** (gán nhãn ×2). WP9/WP10 còn bị chặn bởi lịch tuyển người tham gia.

## Quy tắc kiểm soát tiến độ

1. Mỗi việc phải có **kết quả bàn giao** kiểm tra được; không đánh dấu xong nếu chưa có.
2. Việc nào ước lượng > 1 ngày công thì **tách tiếp** trước khi nhận.
3. Cuối mỗi WP: họp 30 phút rà soát Định nghĩa hoàn thành và cập nhật rủi ro.
4. Việc dự phòng (T3.7) chỉ kích hoạt khi kappa < 0,6 sau hai vòng chỉnh rubric.

## Đánh giá tính khả thi cho 6 tuần (4 người)

**Kết luận nhanh:** Cách chia việc **hợp lý và vừa sức cho 6 tuần**. Bám sát bảng vai trò trong tài liệu đăng ký (TV1 giao diện/log/DB; TV2 độ khó/gán nhãn/chỉ số; TV3 hành vi/thích ứng; TV4 sinh nội dung/dashboard/usability) và các cặp gán nhãn/chấm điểm đều chạy song song được. Quỹ công 6 tuần là 4 × 6 × 5 = **120 person-days**, dùng **88,25** ≈ **74%** → còn ~32 ngày đệm.

**Thay đổi so với bản 5 tuần**
1. **Không cắt phạm vi** — giữ nguyên toàn bộ WP0–WP11 (88,25 person-days). Bỏ phương án dự phòng cắt T9.4/T10.8 ở bản 5 tuần.
2. Tải/tuần giảm từ ~26,5h xuống ~**22,1h/người**; mỗi tuần chỉ ~3–4 ngày công/người.
3. **Tách WP8 (kiểm thử) và WP10 (chạy đánh giá) khỏi tuần cuối:** kiểm thử + pilot + phần lớn buổi usability ở tuần 5; phân tích + báo cáo + demo ở tuần 6. Báo cáo không còn phải chạy song song với việc tuyển/chạy phiên.
4. Chia lại theo chuyên môn (không dồn NLP/thống kê sang TV1), front-load WP1, vá phụ thuộc T5.3/T5.10; TV2 nhận lại fallback NLP, TV4 nhận ROUGE, TV1 nhận QA tách đoạn.

**Rủi ro còn lại**
- Đường găng vẫn tuần tự (mỗi WP một người dẫn dắt): nếu TV2 trượt WP1–WP3 hoặc TV4 trượt WP5 thì dây chuyền trễ. 6 tuần hấp thụ được **một** lần trượt, không hấp thụ được 2–3 lần liên tiếp.
- WP10 bị chặn bởi lịch (tuyển 5–10 người × 2 phiên) → **phải tuyển từ tuần 4**, pilot cuối tuần 4/đầu tuần 5.
- Giữ 2 việc dự phòng chỉ kích hoạt khi cần: T3.7 (kappa < 0,6) và cắt T9.4/T10.8 nếu tuần 5–6 quá tải.

**Lịch 6 tuần (đề xuất)**

| Tuần | TV1 | TV2 | TV3 | TV4 | Mốc bàn giao |
|---|---|---|---|---|---|
| 1 | T0.1–T0.6 (WP0) | T1.1–T1.4 | T9.2 + T4.1 | T0.7 + T5.1 | Repo + DB + CI chạy; 4 tài liệu trích thử; prompt v1; bộ công cụ usability |
| 2 | T1.6 + T1.8 + T4.2 + T4.3 | T1.5, T1.7–T1.9 + T2.1–T2.2 | T4.4–T4.5 | T5.2–T5.4 + T6.1 | 8 tài liệu vào DB; log + API sự kiện; pipeline sinh + khung fallback |
| 3 | T4.10–T4.11 + T5.9 | T2.3–T2.6 + T3.1–T3.2 + T5.7 | T4.6–T4.9 + T3.2 | T5.5–T5.6 + T5.10 + T4.14 | Ngưỡng chốt; rubric pilot; scoring + popup/hỗ trợ; kiểm tra trích dẫn; fallback offline |
| 4 | T4.15 + T6.2 + T7.1 | T3.3–T3.6 + T3.8 | T3.3–T3.4 + T3.6 + T4.12–T4.13 | T6.3–T6.6 + T9.1 + T7.4 | Thích ứng end-to-end; quiz; API dashboard; chốt nhãn train/test; bộ câu hỏi cố định |
| 5 | T7.2–T7.4 + T8.1–T8.3 + T9.5 + T11.1 | T5.8 + T5.11 + T9.3–T9.4 + T11.3 | T10.1 pilot + T10.2 (buổi) + T10.4 | T9.6 + T10.2 + T10.3 + T11.2 | Sản phẩm ổn định; pilot xong; tuyển đủ người; dữ liệu phiên; bắt đầu soạn báo cáo |
| 6 | T8.4–T8.5 + T11.5–T11.9 | T10.5 + T10.7 | T10.6 + T10.9–T10.10 + T11.4 | T10.8 + T10.11 + T11.6 | Phân tích xong; bảng/hình; báo cáo đầy đủ; slide + demo; tag release |

> **Tuần 5 là cao điểm** (chạy usability + bắt đầu viết báo cáo): TV3/TV4 ~5–5,75 ngày công, TV1 ~5. Nếu trễ, cắt 1 buổi usability (T10.2) hoặc hoãn T11.2 sang tuần 6; các mục báo cáo không cần kết quả (T11.1–T11.3) đã bắt đầu từ tuần 5 nên tuần 6 không bị dồn.

## Trạng thái triển khai

| WP | Trạng thái | Ghi chú |
|---|---|---|
| WP0 — Khởi tạo & hạ tầng | ✅ Xong | T0.1–T0.7 đã hoàn thành và kiểm chứng |
| Bootstrap hợp đồng (B0.1–B0.4, B0.8) | 🟡 Đang làm | B0.1 ✅ schema v2 (`0002_content_and_constraints`) + `docs/DATA_CONTRACT.md`; còn B0.2–B0.4, B0.8 |
| WP1–WP11 | ⬜ Chưa | chờ chốt hợp đồng (WP1 chưa xử lý tài liệu theo yêu cầu) |

**WP0 đã làm:**
- **T0.1:** monorepo `frontend/`, `backend/`, `docs/`, `data/`; README, `.gitignore`, `.editorconfig`; `git init`.
- **T0.2:** backend venv + `requirements.txt` (pin) + ruff/black; frontend Vite + React + TS + eslint/prettier.
- **T0.3:** `docker-compose.yml` PostgreSQL 16 + healthcheck; `docker compose config` hợp lệ.
- **T0.4:** SQLAlchemy models 9 bảng + Alembic migration `0001_initial_schema`; sinh SQL offline 25 DDL (4 enum, 9 bảng, 12 index).
- **T0.5:** CI GitHub Actions — backend (ruff, black, pytest) + frontend (lint, build).
- **T0.6:** `docs/CONTRIBUTING.md`, `docs/ASSIGNMENT.md`, `.github/pull_request_template.md`.
- **T0.7:** `docs/REPORT_OUTLINE.md`, `docs/EXPERIMENT_LOG_TEMPLATE.md`.

**Đã kiểm chứng:** backend `pytest` 5/5 pass; `ruff` + `black --check` pass; frontend `eslint` + `tsc` + `vite build` pass; `docker compose config` OK; `alembic upgrade head --sql` render đủ 0001+0002. **Chưa chạy được `alembic upgrade head` live vì Docker daemon tắt** — cần mở Docker Desktop rồi chạy lại.
