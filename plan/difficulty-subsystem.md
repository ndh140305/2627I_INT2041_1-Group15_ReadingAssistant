# Sub-plan: Xác định "thế nào là khó đọc" (difficulty determination)

> **Phạm vi:** tách riêng phần **chấm độ khó tĩnh (intrinsic)** cho một đoạn — tức task **B6 + B8** trong `docs/ASSIGNMENT.md`.
> Plan mẹ: `plan/product-web-app.md`. Schema: `docs/DATA_CONTRACT.md` (v3, task A1). Nhãn người: `docs/BOOTSTRAP_TASKS.md` mục B0.5.
> **Không** bao gồm phần khó đọc theo *hành vi* (C3 dwell/C4 scoring/popup) — đó là "khó hiểu khi đọc", xem mục 11 để biết điểm bàn giao.
> Trạng thái: **kế hoạch** (chưa implement). Các con số ở mục 3 là **đo thực trên 8 PDF trong `data/raw/`**, không phải ước lượng.

## 0. Trạng thái chốt — đọc mục này trước

### 0.1. Ba nghĩa của "khó" — phải phân biệt, tài liệu cũ đang lẫn

Đề tài tên là "Trợ lý **đọc hiểu**", nhưng "khó" trong hệ thống này có **ba nghĩa khác nhau**, đo bằng ba cách khác nhau, ở ba task khác nhau:

| | Nghĩa | Ví dụ | Đo bằng | Thuộc task |
|---|---|---|---|---|
| **A** | **Khó đọc** (bề mặt văn bản) | câu dài nhiều mệnh đề, từ hiếm, cú pháp rối, ký hiệu dày | đặc trưng văn bản + nhãn người | **B6 (slice này)** |
| **B** | **Khó hiểu do thiếu kiến thức nền** | câu chữ đơn giản nhưng cần biết vật lý lượng tử | **không đo được** bằng đặc trưng văn bản | **ngoài phạm vi** |
| **C** | **Khó hiểu khi đang đọc** (hành vi) | dừng lâu, đọc lại, bôi đen, rời tab | dwell time, event log | **C3/C4** |

**Slice này chỉ làm A.** Câu "đoạn này khó hiểu" mà sản phẩm cuối cùng hiển thị là **A ⊕ C** — C4 cộng điểm hành vi vào điểm A. **B không đo được** và phải ghi là hạn chế.

⚠️ **Lỗi từ ngữ trong tài liệu cũ** (đã sửa): rubric B8.1 từng viết "nỗ lực **đọc hiểu**" — cụm này mời người gán nhãn chấm theo B, làm nhiễm nhãn. Đã đổi thành "nỗ lực **đọc câu chữ**" (xem B8.1).

### 0.2. Đã chốt / chưa chốt

**Phương án kỹ thuật chốt (D-23, khôi phục bởi D-32):** `microsoft/deberta-v3-xsmall` **đóng băng** (mean-pool → 384 chiều) **+ 6 đặc trưng bề mặt** → Logistic Regression 3 lớp, train trên nhãn người. Có cơ sở đo được (0.945 trên OneStopEnglish, 10/10 split vượt 0.65).

> **Lịch sử quyết định:** ngày 2026-11-24 nhóm từng loại torch (D-28) và chuyển sang bề mặt+LR (0.741). Sau khi cân nhắc lại, nhóm **chấp nhận torch CPU** và **khôi phục D-23** bằng **D-32**. D-28 giữ lại làm nhật ký. TF-IDF vẫn **bị loại** khỏi vector.

**Q1 = (b) ĐÃ CHỐT:** bổ sung tài liệu **dễ hơn** vào tập huấn luyện (báo phổ thông, sách, Wikipedia) để có đủ phương sai 3 mức. Chi tiết ở D-26.

> **⚠️ Bảng dưới là trạng thái TRƯỚC 2026-11-24.** Q2, Q3 và 4 điểm còn lại **đã chốt hết** — xem **§0.2b**. Giữ bảng để tra vết.

| # | Việc phải chốt trước khi code | Vì sao chặn | Ai quyết |
|---|---|---|---|
| ~~**Q1**~~ | ~~Nguồn nhãn~~ | **ĐÃ CHỐT (b)** — xem D-26 | Nhóm |
| **Q2** | **Chốt A hay B** (D-27): rubric chấm theo *nỗ lực đọc câu chữ* (A) hay *mức hiểu* (B)? | Nếu chấm theo B, nhãn phụ thuộc người chấm và không chuyển được sang PDF khác lĩnh vực. **Đề xuất: chấm A**, vì B không đo được bằng văn bản | Nhóm |
| **Q3** | **Chấp nhận hay không việc phải có torch trong Docker** — đo thật: torch cài **483 MB**, toàn bộ site-packages (torch + transformers + numpy…) **856 MB**, thêm weights DeBERTa-xsmall **~280 MB** → image tăng khoảng **1.1 GB** | Quyết định deploy, không phải kỹ thuật thuần. Nếu không chấp nhận → chỉ dùng fallback bề mặt + LR (đo được **0.741**, vẫn vượt 0.65 nhưng thấp hơn 0.945) | Nhóm |

**Việc có thể làm ngay, không cần chờ Q2–Q3:** B6.1 (đặc trưng bề mặt), B6.9 (embedding extractor), B6.10 (lọc văn xuôi), B6.3 (artifact) — đều là module thuần. Việc **thu thập tài liệu dễ** (theo Q1=b) cũng làm được ngay.

> **Lưu ý về Q3:** dù chọn **không dùng torch**, vẫn **không bỏ được** B8.1–B8.2 (gán 400 nhãn), vì fallback 0.741 cũng là **LR học từ nhãn** — không có nhãn thì chỉ còn Fog thuần (0.585, dưới ngưỡng). Nên Q3 chỉ ảnh hưởng dung lượng image, **không** giảm được công gán nhãn.

## 0.2b. CHỐT 2026-11-24 — trạng thái triển khai

| # | Việc | Chốt | Hệ quả |
|---|---|---|---|
| **Q2** | Nghĩa của "khó" | **A — khó đọc bề mặt** (D-27) | Rubric B8.1 chấm "nỗ lực đọc câu chữ"; **cấm** tiêu chí kiến thức nền |
| **Q3** | torch trong Docker | **CHẤP NHẬN torch CPU** (D-32) | **Khôi phục DeBERTa đóng băng + 6 đặc trưng → LR** (0.945). Image +~1.1 GB. Khôi phục B6.9; B6.12/B6.13 dùng embedding 384d. TF-IDF vẫn bị loại |
| **Q5** | Test set | **Chia theo ĐOẠN**, group theo tài liệu (D-30) | Không cần "2 tài liệu phủ đủ 3 mức"; bỏ rò rỉ bằng group split |
| **Q6** | Dữ liệu dễ lấy từ web | **Reflow** về độ dài đoạn giống PDF + **cùng một segmenter** (D-31) | Tránh lệch miền ranh giới đoạn giữa lúc train và lúc ingest |
| **Q7** | Nguồn dữ liệu dễ | **VOA Learning English + arXiv** (D-31) | VOA public domain (US gov); **bỏ** Wikipedia (CC BY-SA) để tránh ShareAlike lan sang `model.joblib` |

**Định nghĩa đầu ra (`intrinsic_score` / `intrinsic_level` / `confidence` / `is_prose` / `model_used`): chốt ở §4g.**

### Rủi ro của đường D-23/D-32 — phải ghi vào báo cáo

1. **Chuyển miền (D-24).** 0.945 đo trên OneStopEnglish (cùng nội dung viết lại), **không phải** PDF học thuật. Kỳ vọng thật **0.75–0.85**; bắt buộc đo lại trên 400 nhãn nhóm và báo cáo cả hai.
2. **Vector có `n_words`** → LR có thể học "đoạn dài = khó". Bắt buộc kiểm `r(score, n_words) < 0.15` và **ablate `n_words`** nếu vượt.
3. **TF-IDF vẫn bị loại** khỏi vector (0.835 nhưng học chủ đề, khó giải thích, cần quản lý vocab). Vector chốt = embedding 384d ‖ 6 đặc trưng.
4. **Chi phí image +~1.1 GB và 112 s/tài liệu** — đã chấp nhận (D-32); phải chạy embedding trong job nền, không chấm đồng bộ trong request.

## 1. Vấn đề cần chốt

Plan hiện tại chỉ ghi một dòng: *"textstat + wordfreq/AWL → chuẩn hoá 0–1 → cắt 3 mức theo ngưỡng"*. Dòng đó **không quyết định được** 3 câu hỏi mà người code buộc phải trả lời, và mỗi câu nếu chọn sai đều làm hệ thống vô dụng:

1. **Chuẩn hoá theo cái gì?** Theo từng tài liệu (min–max trong tài liệu) hay theo thang tuyệt đối cố định? → quyết định "đoạn này khó" có ý nghĩa tuyệt đối hay chỉ là xếp hạng tương đối.
2. **Ngưỡng 3 mức lấy từ đâu?** Từ phân vị của điểm (luôn ra đúng 1/3 khó) hay từ nhãn người?
3. **Đoạn ngắn thì sao?** Chỉ số đọc (Flesch-Kincaid, Gunning Fog) rất nhiễu với đoạn ngắn — mà đoạn ngắn là **23%** corpus (đo được), không phải "phần lớn" như bản nháp đầu ghi.
4. **(mới, §0.1)** "Khó" là khó **đọc** (A), khó **hiểu do kiến thức nền** (B), hay khó **hiểu khi đang đọc** (C)?

Kế hoạch này chốt 3 câu đầu bằng số đo, câu 4 bằng định nghĩa tường minh, rồi mới chia task.

## 2. Hiện trạng code (baseline 2026-11-10)

| Hạng mục | Trạng thái thật |
|---|---|
| `backend/app/services/difficulty.py` | **Chưa tồn tại** (cả thư mục `services/`) |
| `paragraphs.intrinsic_score` / `intrinsic_level` | Có cột trong `models.py`, nhưng `difficulty_level` là **enum v1**; A1 đổi tên thành `intrinsic_level` |
| Migration head | Chỉ có `0001_initial_schema` (chuỗi v1, chưa v3) |
| Thư viện | venv **chỉ có** `pymupdf`; **chưa có** `textstat`, `wordfreq` (tôi đã cài để đo — chưa pin vào `requirements.txt`) |
| `data/labels/` | **Chưa tồn tại** → B8 chưa có nhãn để chạy |
| Tests | `test_health.py`, `test_models.py` |

→ B6 **không thể** bắt đầu phần tích hợp trước A1 (schema) và B3/B4 (đoạn/câu). Nhưng phần **module thuần + hiệu chuẩn trên file PDF** làm được ngay, độc lập.

## 3. Bằng chứng đo được (đã chạy thật)

Đo trên 8 PDF trong `data/raw/`, 8 trang đầu mỗi tài liệu (đúng cách `data/finalize_sources.py` đã đếm).

**3.1 Quy mô & độ dài đoạn**

| | Giá trị |
|---|---|
| Tổng đoạn (8 trang × 8 tài liệu) | **292** |
| Số từ/đoạn: trung vị | **70** (p10 = 25, p90 = 181) |
| Đoạn < 40 từ | **68 / 292 = 23%** |
| Đoạn < 25 từ | ~13% |

**3.2 Chỉ số đọc không ổn định ở đoạn ngắn**

So Flesch-Kincaid trên *n* từ đầu với trên 150 từ đầu (54 đoạn ≥150 từ):

| Lấy *n* từ đầu | 20 | 30 | 40 | 60 |
|---|---|---|---|---|
| Sai lệch trung bình (bậc FK) | **3.54** | 2.94 | 2.44 | 2.08 |
| p90 sai lệch | 6.80 | 4.99 | 4.81 | 4.09 |

→ Với trung vị 70 từ/đoạn, **đa số đoạn nằm dưới ngưỡng tin cậy** của FK/Fog (khuyến nghị ≥100 từ). Chấm thô là chấm nhiễu. Đây là lý do phải có bước co ngót (mục 6).

**3.3 Chuẩn hoá min–max theo tài liệu là sai hướng**

Áp cùng một công thức, so 2 cách chuẩn hoá trên từng tài liệu:

| Tài liệu | n | min–max **trong tài liệu** (dễ/vừa/khó) | **Thang tuyệt đối** cố định từ train |
|---|---:|---|---|
| doc01 | 30 | 10/10/10 | 15/11/4 |
| doc02 | 52 | 17/17/18 | 31/16/5 |
| doc03 | 33 | 11/11/11 | 5/18/10 |
| doc04 | 28 | 9/9/10 | **21/6/1** |
| doc05 | 39 | 13/13/13 | 9/13/17 |
| doc06 | 16 | 5/5/6 | **1/3/12** |
| doc07 | 53 | 17/18/18 | 12/16/25 |
| doc08 | 41 | 13/14/14 | 3/14/24 |

→ Min–max theo tài liệu **luôn** ép đúng 1/3 đoạn thành "khó", kể cả một bài rất dễ (doc04) hay rất khó (doc06). Với sản phẩm cho người dùng tự upload PDF, điều này **sai về mặt ngữ nghĩa**: người đọc một bài dễ sẽ bị tô đỏ 34% nội dung.

**3.4 Khái quát hoá sang tài liệu chưa thấy** (bounds + ngưỡng học từ 6 tài liệu train, áp lên 2 tài liệu test = mô phỏng PDF mới của người dùng):

| | Kết quả |
|---|---|
| Bounds học từ train | FK `[-0.11, 47.32]`, Fog `[3.55, 51.60]`, rare `[0, 0.71]`, mean-zipf `[2.01, 5.89]` |
| Ngưỡng train (p33/p66) | `0.184` / `0.237` |
| doc04 (held-out) | 21/6/1, điểm trung bình 0.149 |
| doc05 (held-out) | 10/13/16, điểm trung bình 0.220 |

→ Thang tuyệt đối **khái quát hoá được** và giữ đúng sắc thái của tài liệu; không cần fit lại theo từng file.

**3.5 Tương quan đặc trưng ↔ điểm**

| Đặc trưng | r với điểm |
|---|---|
| Flesch-Kincaid | +0.762 |
| Gunning Fog | +0.772 |
| Tỉ lệ từ hiếm (zipf<3) | +0.541 |
| mean zipf | −0.536 |
| số từ | +0.058 (≈0 → điểm **không** bị thiên theo độ dài, tốt) |

**3.6 Thông lượng:** 4.4 ms/đoạn → 400 đoạn ≈ **1.76 s/tài liệu**. Không phải nút cổ chai; chạy đồng bộ trong ingest là đủ.

## 4. Cơ sở lý luận — và giới hạn của nó

> ⚠️ **Đọc mục này trước khi tin vào công thức.** Không có bài báo nào định nghĩa "một đoạn văn là khó đọc". Bốn đặc trưng dưới đây là **ghép từ bốn nguồn khác nhau**, do nhóm tự đặt trọng số. Chúng là **prior**, không phải chuẩn.

| Thành phần | Nguồn thật | Được kiểm chứng trên | Giới hạn khi dùng cho đoạn 70 từ |
|---|---|---|---|
| Flesch-Kincaid | Kincaid, Fishburne, Rogers & Chissom (1975), *Derivation of New Readability Formulas*, NTEC/DTIC ADA006655 | **531 lính hải quân** trong 4 trường kỹ thuật | Hiệu chuẩn cho **toàn văn bản kỹ thuật**, không cho đoạn trích; chỉ đo câu + âm tiết |
| Gunning Fog | Gunning (1952) | Báo chí phổ thông | Phạt từ đa âm tiết → thiên lệch với thuật ngữ gốc Latinh/Hy Lạp |
| `rare_share` (`zipf < 3.0`) | Brysbaert & New (2009) SUBTLEX; thang Zipf trong `wordfreq` | Tâm lý học nhận diện từ | Zipf 3 = **1 lần/triệu từ** — đây là **quy ước tần suất**, *không phải* ngưỡng "khó" do nghiên cứu nào chốt. Ngưỡng 3.0 do nhóm chọn. |
| `awl_out_share` | Coxhead (2000), *A New Academic Word List*, TESOL Quarterly 34(2) | Corpus 3.5M từ, 400+ văn bản học thuật | Đo "từ học thuật **phổ biến**", không đo "khó". Bài vật lý/ML đầy từ ngoài AWL nhưng dễ với người trong ngành. |

**Văn liệu phản biện chính cách làm công thức cố định:**
- Công thức đọc hiểu **không đo mức hiểu**; chúng bỏ qua gần như mọi yếu tố tạo khó khăn (AHRQ, *Use Caution With Readability Formulas*).
- Sáu công thức cho **cùng một đoạn** có thể lệch nhau **4 bậc lớp**.
- Hu & Nation (2000) — nguồn hay được viện dẫn nhất cho "98% coverage" — chỉ dựa trên **66 sinh viên**, hồi quy đơn; replication của Pellicer-Sánchez cho thấy điểm hiểu tăng **liên tục từ 90%**, không có bậc 98% rõ ràng. → **Không** dùng làm chuẩn.
- Hướng có cơ sở hơn: **mô hình học có giám sát trên nhãn người** (feature-based classifier / BERT cho CEFR), không phải công thức bất biến. Xem Coh-Metrix (Graesser et al. 2004) cho thấy chỉ số bề mặt thiếu chiều **liên kết** (cohesion).

**Kết luận cho slice này:**
1. **Chuẩn gốc là nhãn người** (rubric B8.1), không phải công thức. Công thức là xấp xỉ rẻ để tái tạo phán đoán đó trên tài liệu chưa gán nhãn.
2. Vì vậy D-15 fit trọng số + ngưỡng **trên nhãn**, và D-18 nghiệm thu bằng **macro-F1** — nếu công thức không khớp nhãn thì công thức sai, chứ không phải nhãn sai.
3. Trọng số `0.30/0.30/0.25/0.15` trong §6 là **điểm khởi đầu tạm**, **không** phải hằng số khoa học; B6.4 ghi đè bằng giá trị fit.
4. Những gì 4 đặc trưng này **không** bắt được (phải ghi vào hạn chế báo cáo): mạch hồi chỉ/tiền giả định, mật độ công thức & tham chiếu ngoài (`Eq. 3`, `Figure 2`), độ trừu tượng, kiến thức nền chuyên ngành.

## 4c. Có model pretrained — và tôi đã đo nó (2026-11-13)

> **ĐỌC TRƯỚC:** §4c–§4f là **nhật ký đo** để hiểu vì sao chọn phương án. **Quyết định triển khai đã đổi ngày 2026-11-24 (D-28): không dùng torch**, nên DeBERTa bị loại khỏi runtime; kết luận triển khai nằm ở **§0.2b**.

**Có.** Model phù hợp nhất tìm được: **`agentlans/deberta-v3-base-readability-v2`** (Apache-2.0, 184M tham số).
- Task: **regression → grade level** (số năm học ước tính), không phải phân loại 3 mức.
- Train trên **105.000 đoạn** văn bản (50–2000 ký tự), nguồn gồm **ArXiv Abstracts-2021**, FineWeb-Edu, TinyStories, Wikipedia → **đúng lĩnh vực corpus của nhóm**.
- RMSE 0.5038 trên tập validation 20% (base), 0.6296 (xsmall).

**Đã chạy thật trên 292 đoạn của 8 PDF** (`data/raw/`) và so với công thức §6:

| | Model DeBERTa-base | Công thức bề mặt |
|---|---|---|
| Thang | grade 2.77 – 23.85 (med 13.64, sd 4.32) | 0.036 – 0.666 (med 0.21) |
| **Tương quan với FK** | **r = +0.916** | r = +0.762 |
| Tương quan với Fog | r = +0.913 | r = +0.772 |
| **Tương quan với `rare_share`** | **r = −0.130** | r = +0.541 |
| Tương quan với mean-zipf | r = +0.099 | r = −0.536 |
| Tương quan với độ dài | r = +0.237 | r = +0.058 |
| **Model ↔ Công thức** | **r = +0.690** | |

**Ba kết luận quan trọng:**
1. Model **chủ yếu học lại Flesch-Kincaid** (r = 0.916). Nó không vượt trội về chiều ngữ nghĩa như kỳ vọng — ít nhất trên corpus này.
2. Model **không** khớp với giả thuyết "từ hiếm gây khó" (r = −0.130, *ngược dấu*). Nghĩa là trọng số `0.25` cho `rare_share` trong công thức §6 **không có cơ sở từ model**. Đây là lý do D-15 phải fit trên nhãn người, không tin trọng số tự đặt.
3. **Model ↔ công thức chỉ r = 0.690** → hai bên **không thay thế nhau**; chênh lệch 31% phương sai là phần cần nhãn người phân xử.

**Chi phí thực đo (CPU 6 thread, 128 đoạn):**

| Model | Params | Load | Suy luận | r so với base |
|---|---:|---:|---:|---:|
| deberta-v3-**base**-v2 | 184M | 3.5 s | **0.73 s/đoạn** | 1.000 |
| deberta-v3-**xsmall**-v2 | 71M | 34.7 s | **0.28 s/đoạn** | **+0.986** |
| multilingual-e5-small | 118M | 30.4 s | 0.16 s/đoạn | **−0.908** (đảo chiều!) |

- **xsmall ≈ base** (r = 0.986) mà nhanh 2.6× → chọn **xsmall** nếu dùng model.
- `multilingual-e5-small-aligned-readability` cho tương quan **âm** → **không dùng**; cảnh báo: không phải model nào có tag "readability" cũng cùng chiều điểm.
- **0.28 s/đoạn** = 400 đoạn ≈ **112 s/tài liệu** trên CPU → **không** chạy được đồng bộ trong request; phải là job nền (đã có `ingest_jobs`).
- Tất định: 2 lần chạy cùng kết quả. 6/292 đoạn bị cắt ở 512 token (đoạn > 512 token cần chia nhỏ hoặc bỏ).

**Rủi ro chất lượng đã thấy trực tiếp:** model cho **grade 2.77** cho một đoạn rác toàn số liệu (`SFT 57.2 ± 1.7% 51.1 ± 1.9% …`) và **4.62** cho đoạn 3 từ. Tức model **không tự phát hiện được đoạn không phải văn xuôi** — cần bước lọc/`confidence` như D-16, nếu không UI sẽ tô xanh cho rác.

### 4c-bis. ⚠️ Kiểm chứng trên benchmark có NHÃN NGƯỜI — model KHÔNG đạt

Tôi đã chạy trên **OneStopEnglish** (Vajjala & Lučić 2018) — corpus chuẩn của ngành cho đúng bài toán này: 567 văn bản tiếng Anh, **cùng một bài viết ở 3 mức do người viết lại** (elementary/intermediate/advanced), chia train/test **theo bài** để không rò rỉ.

| Phương pháp | macro-F1 | Accuracy |
|---|---:|---:|
| DeBERTa-xsmall readability (pretrained) | **0.587** | 0.586 |
| Gunning Fog (công thức) | 0.585 | 0.579 |
| Flesch-Kincaid (công thức) | 0.562 | 0.565 |
| FK + Fog kết hợp | 0.522 | 0.533 |
| model + công thức (z-average) | 0.536 | 0.540 |
| *baseline đoán lớp đa số* | *0.172* | *0.333* |
| **Ngưỡng nghiệm thu D-05/D-18** | **0.65** | |

Pairwise AUC của model: elementary↔intermediate **0.791**, intermediate↔advanced **0.707**, elementary↔advanced **0.901**.

**Phát hiện quan trọng nhất:** trong **cùng một bài** (nội dung y hệt, chỉ khác mức viết lại), chỉ **31/189 = 16.4%** trường hợp model cho điểm tăng đơn điệu E<M<A. Tức model **không nhận ra** việc "cùng nội dung, viết lại đơn giản hơn" — nó phản ứng với *chủ đề/từ vựng bề mặt*, không với *độ phức tạp do người viết kiểm soát*.

**Hai kết luận buộc sửa kế hoạch:**
1. **Model không vượt công thức** trên nhãn người (0.587 vs 0.585 Fog) — khoảng cách nằm trong nhiễu. Lợi ích của model là **không đáng kể** so với chi phí 112 s/tài liệu + torch.
2. **Cả hai đều dưới ngưỡng 0.65.** Không có giải pháp "có sẵn dùng được" nào đạt yêu cầu của chính nhóm đề ra.

**Về dataset của model:** `agentlans/readability` (105k đoạn dùng để train model trên) có nhãn **là trung bình của 6 công thức đọc hiểu**, không phải nhãn người. Nghĩa là model này **học lại công thức** — điều đó giải thích r = 0.916 với FK đo được ở mục 4c. Nó không phải một chuẩn độc lập.

**Bối cảnh văn liệu (Vajjala 2021, survey ARA):** tác giả khảo sát 20 năm nghiên cứu và kết luận **chưa có sự đồng thuận về SOTA**, thiếu tool dùng được, và — quan trọng nhất — **chưa có nghiên cứu nào chứng minh nhãn cấp độ của corpus thực sự tương quan với mức hiểu của người đọc**. Một nghiên cứu trên paired graded corpus còn cho thấy nhãn cấp độ **không ảnh hưởng** đến comprehension của người đọc. Vậy cả "nhãn người" cũng không phải chân lý tuyệt đối — nó là **quy ước của người soạn tài liệu**.

**Điều này nghĩa là gì cho kế hoạch:** mục tiêu "xác định thế nào là khó đọc" **chưa có giải pháp đạt**. Cần hạ tham vọng và chọn một trong ba hướng ở §4e.

#### 4f. ✅ CHỐT PHƯƠNG ÁN — và đây là cơ sở số

Tôi đã đo thêm hai thí nghiệm để chọn giữa các hướng. **Kết quả đảo ngược kết luận ở §4e**: không cần fine-tune, không cần đổi sang ranking. Chỉ cần **học có giám sát một lớp mỏng trên đặc trưng đóng băng**.

**Thí nghiệm A — học từ nhãn người (Logistic Regression trên đặc trưng rẻ):**

| Đặc trưng | macro-F1 (mean 10 split) | sd | min | thắng 0.65? |
|---|---:|---:|---:|---:|
| 6 đặc trưng bề mặt thủ công | **0.741** | 0.026 | 0.694 | **10/10** |
| TF-IDF char 2–5 gram | 0.835 | 0.030 | 0.797 | 10/10 |
| TF-IDF char + 250 mẫu (ngân sách D-17) | 0.736 | 0.041 | 0.655 | — |

**Thí nghiệm B — model pretrained làm bộ trích đặc trưng (đóng băng), LR phía trên:**

| Đặc trưng | macro-F1 | sd | min | thắng 0.65? |
|---|---:|---:|---:|---:|
| **DeBERTa-v3-xsmall đóng băng + LR** | **0.932** | 0.013 | 0.902 | **10/10** |
| DeBERTa + 6 đặc trưng bề mặt | **0.945** | 0.015 | 0.906 | 10/10 |
| DeBERTa **chỉ 250 mẫu** | **0.927** | 0.011 | 0.909 | 10/10 |
| DeBERTa + bề mặt, 250 mẫu | 0.940 | 0.014 | 0.916 | 10/10 |
| *(so sánh) DeBERTa zero-shot như model có sẵn* | *0.587* | — | — | 0/10 |

**Đây là mấu chốt giải thích mọi kết quả trước đó:** model `agentlans/deberta-v3-readability` zero-shot chỉ đạt 0.587 **không phải vì DeBERTa yếu**, mà vì nó được train trên nhãn là **trung bình 6 công thức**, không phải nhãn người. Khi dùng **cùng kiến trúc DeBERTa** nhưng học trên **nhãn người**, F1 nhảy từ **0.587 → 0.932**. Chênh lệch +0.345 chính là giá trị của nhãn người — và là bằng chứng định lượng cho D-19.

**Phương án chốt (D-23):**

```
DeBERTa-v3-xsmall (đóng băng, mean-pool)  →  vector 384 chiều
        + 6 đặc trưng bề mặt (wps, syll/word, poly, long6, ttr, n_words)
        ↓
Logistic Regression 3 lớp (huấn luyện trên 400 đoạn nhãn của nhóm)
        ↓
intrinsic_score + 3 mức
```

| Yêu cầu | Cách đáp ứng | Bằng chứng |
|---|---|---|
| **Có cơ sở cụ thể** | Học có giám sát trên nhãn người — đúng hướng Vajjala 2021 chỉ ra; baseline định lượng đầy đủ | 0.945 vs 0.585 zero-shot vs 0.172 đoán bừa |
| **Được dùng model có sẵn** | `microsoft/deberta-v3-xsmall` (71M, Apache-2.0) — **đóng băng**, chỉ train LR | 250 mẫu đã đạt 0.927, không cần fine-tune |
| **Vượt ngưỡng 0.65** | 0.945 ± 0.015, **min 0.906** qua 10 lần chia | 10/10 split vượt, biên an toàn rất lớn |
| **Rẻ** | Trích embedding 1 lần/đoạn, cache; LR train < 1 s | 0.28 s/đoạn cho embedding; LR suy luận ~µs |
| **Không overfit với 400 đoạn** | LR chỉ 384×3 + 6 tham số; đã kiểm ở 250 mẫu vẫn 0.927 | sd chỉ 0.011–0.015 |
| **Tất định** | Embedding đóng băng + LR tất định | đã kiểm 2 lần chạy giống nhau |

**Điều chỉnh so với kế hoạch cũ:**
- **Bỏ** việc fit trọng số công thức (B6.4 cũ) — thay bằng train LR (đơn giản hơn, tốt hơn nhiều).
- **Giữ** công thức bề mặt làm **fallback** khi không có model/offline (vẫn 0.741 nếu LR trên đặc trưng thủ công, hoặc 0.585 nếu dùng Fog thuần).
- **Giữ** D-16 (co ngót đoạn ngắn) và B6.10 (lọc văn xuôi) — vẫn cần vì đặc trưng bề mặt nhạy với đoạn ngắn.
- **Không cần** fine-tune DeBERTa (hướng B cũ) — đắt hơn mà không cần thiết.

**Rủi ro trung thực cần ghi:**
1. Con số 0.945 đo trên **OneStopEnglish** (bài báo tiếng Anh viết lại), **không phải** PDF học thuật của nhóm. Chuyển domain sẽ giảm — phải đo lại trên 400 đoạn nhãn thật và **báo cáo cả hai** con số.
2. OneStopEnglish có **cùng nội dung ở 3 mức** → đặc trưng dễ học hơn corpus thật (nơi mỗi đoạn là chủ đề khác nhau). Kỳ vọng thực tế trên corpus nhóm **thấp hơn 0.945**, có thể về 0.75–0.85.
3. Nếu < 0.65 trên dữ liệu thật → quay lại **B (fine-tune)** hoặc **C (ranking)** đã chuẩn bị ở §4e.

## 4d. Chốt: dùng model hay công thức?

| | Model pretrained | Công thức bề mặt |
|---|---|---|
| Chất lượng ngữ nghĩa | Tốt hơn (học từ 105k đoạn) | Chỉ bề mặt |
| Chi phí | 112 s/tài liệu CPU, cần torch (~800MB) | 1.8 s/tài liệu, không phụ thuộc nặng |
| Offline / Docker | Nặng, cần tải weights lần đầu | Nhẹ, chạy mọi nơi |
| Giải thích được | Khó (hộp đen) | Rõ từng thành phần |
| Tất định | Có (đã kiểm) | Có |

**Đề xuất ban đầu (D-20)** dùng model xsmall làm điểm chính, công thức làm fallback, lọc đoạn không phải văn xuôi. **Nhưng §4c-bis bác bỏ phần "model tốt hơn"**: model chỉ đạt F1 0.587 trên nhãn người (≈ Fog 0.585) với chi phí gấp 60×. Xem §4e.

## 4e. Ba hướng đi, sau khi biết cả hai đều không đạt 0.65

| # | Hướng | Đạt 0.65? | Chi phí | Đánh giá |
|---|---|---|---|---|
| **A** | **Hạ ngưỡng + báo cáo trung thực**: dùng Fog (rẻ nhất, 0.585), ghi rõ hạn chế | Không (0.585) | ~0 ngày | Trung thực nhưng mục tiêu đồ án yếu |
| **B** | **Fine-tune trên nhãn của chính nhóm** (400 đoạn): `microsoft/deberta-v3-xsmall` rồi train | **Có khả năng** | 2–3 ngày + cần nhãn | Đúng hướng văn liệu, nhưng 400 đoạn **rất ít** → rủi ro overfit cao |
| **C** | **Đổi sang học thứ hạng** (pairwise ranking) thay vì 3 lớp cứng | Có khả năng | ~1.5 ngày | Lee & Vajjala (2022): ranking **generalize tốt hơn** classification; sản phẩm chỉ cần *xếp hạng* đoạn khó để tô màu + chọn top-60 |

**Đề xuất: C + A.** Vì
1. Sản phẩm cần "đoạn nào khó hơn" để tô màu và chọn top-60 sinh nội dung → **xếp hạng là đủ**, không cần lớp tuyệt đối.
2. Thước đo chuyển sang **Spearman/Kendall với nhãn** thay vì macro-F1 3 lớp → né đúng nguồn sai số lớn nhất: ma trận nhầm lẫn cho thấy model gần như chỉ nhầm giữa **hai lớp kề nhau** (E→M 35, M→A 34), hầu như không nhầm E→A (4 ca).
3. Vẫn hiển thị 3 màu, nhưng suy ra từ **phân vị trong tài liệu** và **ghi rõ** là "tương đối trong tài liệu".
4. Fallback: giữ Fog nếu hết tài nguyên.

Nếu bắt buộc đúng chỉ tiêu F1 ≥ 0.65 như D-05, phải chọn **B** — và ghi rõ rủi ro overfit với 400 đoạn.

## 4b. Quyết định đã chốt cho phần này

Đã ghi vào `docs/DECISIONS.md` (D-14…D-31). Tóm tắt các quyết định còn hiệu lực sau 2026-11-24:

| ID | Chốt | Vì sao (bằng chứng) |
|---|---|---|
| **D-14** | Chuẩn hoá bằng **bounds tuyệt đối cố định** học từ corpus train (dùng cho scaler của LR); **cấm** min–max theo tài liệu. | 3.3 — min–max ép 1/3 khó bất kể nội dung |
| **D-15** | **Đường chính:** LR trả xác suất → `argmax`, **không cần ngưỡng cắt**. **Cấm** phân vị cố định. | Ranh giới lớp do dữ liệu quyết định, không phải tham số tay |
| **D-16** | Co ngót FK/Fog về trung vị tài liệu **chỉ còn ở đường Fog fallback**; đường chính xử lý đoạn ngắn bằng `confidence=low` (§4g). | 3.1/3.2 — trung vị 70 từ; đường chính không dùng FK/Fog trong vector |
| **D-17** | Nhãn người: **400 đoạn, phân tầng theo MỨC** (~133×3), 2 người gán độc lập, kappa ≥ 0.6. | Cần đủ 3 mức để LR học ranh giới |
| **D-18** | Nghiệm thu: **macro-F1 ≥ 0.65** trên tập test **chia theo đoạn, group theo tài liệu** (D-30) + bootstrap CI 1000 + ma trận nhầm lẫn + F1 theo tài liệu. | D-05, tránh một số macro che tài liệu yếu |
| **D-32** | **Khôi phục D-23**: chấp nhận torch CPU, dùng `deberta-v3-xsmall` đóng băng + 6 đặc trưng → LR (0.945). D-28 (bỏ torch) bị đảo. **TF-IDF vẫn bị loại.** | Đã cân nhắc lại: chất lượng +0.2 F1 đáng đổi lấy ~1.1 GB image |
| **D-29** | Định nghĩa `intrinsic_level = argmax`, `score = E[lớp]`, `confidence` theo `max(p)`, `model_used ∈ {deberta+lr, surface+lr, fog}` — xem §4g. | Tránh level/score mâu thuẫn |
| **D-30** | Chia train/test **theo đoạn**, group theo tài liệu. | Nhiều nguồn/mức, "2 tài liệu" không phủ nổi 3 mức |
| **D-31** | Nguồn dễ: **VOA + arXiv**; **bắt buộc reflow** + cùng segmenter. | License an toàn; tránh lệch miền ranh giới đoạn |

## 4g. Định nghĩa đầu ra — CHỐT 2026-11-24

Ký hiệu: LR trả xác suất 3 lớp `p_e, p_m, p_h` (tổng = 1) cho một đoạn **đã qua lọc prose**.

### `intrinsic_level` — nguồn sự thật để tô màu

```
level = argmax(p_e, p_m, p_h)  →  "easy" | "medium" | "hard"
```

UI tô màu **theo `level`**. **Không** suy level từ `intrinsic_score` bằng ngưỡng (tránh tái sinh lỗi phân vị cố định của D-15).

### `intrinsic_score` — thang liên tục để xếp hạng

```
intrinsic_score = 0.5 + (p_hard − p_easy) / 2        ∈ [0, 1]
```

Đúng bằng `E[lớp]` với mã easy=0 / medium=0.5 / hard=1 (vì `p_m = 1 − p_e − p_h` triệt tiêu). Tính chất:
- 0 = chắc chắn dễ · 1 = chắc chắn khó · **0.5 = cân bằng easy/hard**.
- **Nhất quán với argmax qua mốc 0.5:** `easy` là argmax ⇒ `p_e > p_h` ⇒ score < 0.5; `hard` là argmax ⇒ score > 0.5. (Medium có thể ở hai phía 0.5 — bình thường, medium là "phần dư".)
- Dùng để **xếp hạng top-60** và làm **prior** cho C4; **không** dùng để cắt mức.

### `confidence` — dải rời rạc cho UI

```
maxp = max(p_e, p_m, p_h) ∈ [1/3, 1]
band = "low"    nếu maxp < 0.50
       "medium" nếu 0.50 ≤ maxp < 0.75
       "high"   nếu maxp ≥ 0.75
```

**Ghi đè `low`** bất kể model khi: `n_words < 25`, hoặc đoạn sát biên lọc prose. Lưu kèm `maxp` thô trong payload nếu cần debug.

### `is_prose`

`false` → `intrinsic_score = NULL`, `intrinsic_level = NULL`, `confidence = "na"`. Không tô màu, không vào top-60.

### `model_used`

`"deberta+lr"` | `"surface+lr"` | `"fog"` — bắt buộc trả trong API và `/api/health` (`difficulty_backend`). (Đã loại `"tfidf+lr"`.)

### Bất biến kiểm thử

1. Trên vector xác suất giả: `level == argmax` và `score` cùng dấu với `p_h − p_e`.
2. `is_prose = false` ⇒ 3 trường kia NULL/`"na"`.
3. `r(intrinsic_score, n_words) < 0.15` trên corpus đo.
4. Tất định: cùng `(text, model.joblib)` → cùng score/level/confidence.

### Lưu trữ (cần A1 bổ sung)

`paragraphs` phải có thêm **`intrinsic_confidence`** (enum/`varchar`: `low|medium|high|na`, nullable) và **`model_used`** (`varchar`, nullable) — nếu không, API không trả được §4g mà không join runtime. `intrinsic_score`/`intrinsic_level` đã có trong schema v3.

## 5. Kiến trúc & dữ liệu

```
data/raw/*.pdf
   │ (B3 extract, B4 segment — đã có page_no/ordinal)
   ▼
difficulty.is_prose(text) ──► bool          (B6.10)
   │
   ▼
difficulty.features(text) ──► {n_words, words_per_sent, syl_per_word, poly_share, long6_share, ttr}
   │                           (+ fk, fog chỉ để báo cáo đối chứng)
   ▼
DeBERTa-v3-xsmall đóng băng, mean-pool ──► vector 384  (B6.9)
   │
   ▼
concat [384 ‖ 6] → scaler + LR (model.joblib) ──► p_e, p_m, p_h
   │
   ▼
§4g: intrinsic_level = argmax · intrinsic_score = 0.5 + (p_h−p_e)/2 · confidence
   │
   ▼
ingest ghi paragraphs.{intrinsic_score, intrinsic_level, intrinsic_confidence, model_used}  →  API B6.6
```

**Artifact hiệu chuẩn** — nguồn chân lý duy nhất, có version:

`data/calibration/difficulty_v1.json` (metadata) + `data/calibration/model.joblib` (trọng số thật)

```json
{
  "version": "v1",
  "created": "2026-11-..",
  "encoder": "microsoft/deberta-v3-xsmall",
  "embedding_dim": 384,
  "feature_names": ["n_words", "words_per_sent", "syl_per_word", "poly_share", "long6_share", "ttr"],
  "scaler": "trong model.joblib",
  "class_order": ["easy", "medium", "hard"],
  "confidence_cutoffs": {"low_lt": 0.50, "high_ge": 0.75, "min_words_low": 25},
  "fallback": {"shrink": {"alpha_ref_words": 100, "alpha_min": 0.25}, "fog_bounds": [3.55, 51.60]},
  "fit": {"train_docs": [], "split": "paragraph-level, grouped by document (D-30)", "macro_f1": null, "n_labeled": 0}
}
```

> **Sửa so với trước:** bỏ `weights`/`cutoffs`/`bounds` của công thức — đường chính không dùng chúng. `bounds`/`shrink` chỉ còn cho nhánh Fog fallback. `difficulty_v1.json` **không** chứa trọng số học được; trọng số (scaler + LR) nằm trong `model.joblib`, embedding do encoder cố định sinh ra.

`fit.macro_f1` chỉ được điền ở B8.3. Đổi bất kỳ số nào (encoder, feature set, cutoffs) → `difficulty_v2.json` + `model_v2.joblib` + PR + ghi vào `docs/DECISIONS.md`.

## 6. Đặc trưng bề mặt — thành phần của vector chính

> ✅ **Cập nhật 2026-11-24 (D-32):** 6 đặc trưng bề mặt là **một phần của vector chính** — nối với embedding 384d của DeBERTa rồi mới vào LR (§4f, 0.945). Các trọng số công thức `w_fk/w_fog/w_rare/w_awl` bên dưới **không dùng làm điểm**; FK/Fog chỉ để **báo cáo đối chứng**, `rare_share`/`awl` đã bị bỏ.
> Giữ mục này vì: (a) định nghĩa 6 đặc trưng dùng cho LR; (b) giải thích vì sao min–max theo tài liệu bị bác bỏ; (c) công thức là đường fallback Fog.

Với đoạn có `n` từ, tài liệu có trung vị `fk_doc`, `fog_doc`:

```
α          = clamp(n / 100, 0.25, 1.0)              # D-16
fk_eff     = α·fk_para + (1−α)·fk_doc
fog_eff    = α·fog_para + (1−α)·fog_doc
if n < 25:  dùng nhánh từ vựng, bỏ fk/fog, confidence = low
n_fk       = minmax(fk_eff, bounds.fk)              # kẹp về [0,1], FK âm → 0
...
intrinsic_score = w_fk·n_fk + w_fog·n_fog + w_rare·n_rare + w_awl·n_awl
intrinsic_level = easy  nếu score < easy_max
                  medium nếu score < medium_max
                  hard   nếu còn lại
```

- `rare_share` = tỉ lệ token có `zipf_frequency(word,"en") < 3.0`. **Ngưỡng 3.0 là quy ước tần suất do nhóm chọn** (xem §4), không phải giá trị từ nghiên cứu; B6.4 có thể fit lại.
- `awl_out_share` = tỉ lệ lemma **không** thuộc Academic Word List (570 headword, Coxhead 2000; nguồn Victoria University of Wellington — vendor trong `data/resources/awl_headwords.txt`).
- `w_*` là **tham số fit** (B6.4), không phải hằng số. Giá trị trong artifact §5 chỉ là khởi điểm.
- Điểm **không phụ thuộc độ dài đoạn** (đã kiểm: r = +0.058); giữ đặc tính này làm test hồi quy.

**Bắt buộc bổ sung ở B6.4 — đối chứng baseline:** phải báo cáo không chỉ macro-F1 của mô hình, mà cả F1 của **hai baseline** để chứng minh công thức có giá trị: (a) luôn đoán lớp đa số, (b) đoán theo độ dài đoạn. Nếu mô hình không vượt baseline rõ ràng → kết luận trung thực là "công thức bề mặt không đủ", và ghi vào hạn chế báo cáo thay vì tô màu sai cho người đọc.

## 7. Nhiệm vụ chi tiết

> Mỗi việc ≤ 1 ngày công (6h). Cột **Owner** theo workstream B/TV2 trừ khi ghi khác.

| Mã | Việc | Ngày công | Phụ thuộc |
|---|---|---:|---|
| B6.1 | Module trích đặc trưng bề mặt (6 đặc trưng) | 0.5 | — |
| B6.2 | Nguồn từ vựng (chỉ còn dùng cho báo cáo/đối chứng) | 0.25 | B6.1 |
| B6.3 | Chuẩn hoá + artifact hiệu chuẩn | 0.5 | B6.1 |
| **B6.9** | **DeBERTa-v3-xsmall embedding extractor** (đóng băng, lazy-load, batch, cache) | 1.0 | B6.1 |
| **B6.10** | **Lọc đoạn không phải văn xuôi** | 0.5 | B6.1 |
| **B6.12** | **Train LR 3 lớp** trên 400 nhãn — vector = **embedding 384d ‖ 6 đặc trưng** (TF-IDF đã loại); lưu `model.joblib` (scaler + LR) | 0.75 | B6.9, B6.1, B8.2 |
| **B6.13** | **Đường suy luận**: lọc prose → embedding + đặc trưng → scaler + LR → score/level/confidence theo §4g | 0.5 | B6.12 |
| **B6.11** | **Fallback**: LR trên 6 đặc trưng khi thiếu model → Fog thuần nếu thiếu cả hai + healthcheck | 0.5 | B6.1, B6.13 |
| B6.6 | Tích hợp ingest + API (job nền) | 0.75 | B6.13, B6.11, A1, B4 |
| B6.7 | Test (golden, biên, tất định, chuyển domain) | 1.0 | B6.13 |
| B6.8 | Contract `docs/CONTRACTS/difficulty.md` | 0.5 | B6.12 |
| B8.1 | Rubric 3 mức + giao thức lấy mẫu | 0.75 | B4 |
| **B8.0** | **Thu thập tài liệu DỄ (Q1=b)** — chọn nguồn, tải, kiểm license, ghi `data/sources.md` | 1.0 | — |
| B8.2 | Gán nhãn 2 người + kappa (×2 người, độc lập) | 1.5 (mỗi người) | B8.1, B8.0 |
| B8.3 | `scripts/eval_f1.py` + bootstrap CI + so sánh 4 baseline | 0.75 | B6.12, B8.2 |
| B8.4 | Nối CI trên file nhãn đóng băng | 0.25 | B8.3 |

**Tổng lịch:** ~12.5 ngày công · **person-days:** ~14.5 (do B8.2 ×2) — theo D-32 (có lại B6.9 + hạ tầng torch/weights).

### B8.0 — Thu thập tài liệu DỄ (theo Q1 = b)
**Mục tiêu:** có đủ đoạn ở lớp "dễ" và "vừa" để model học được thang 3 mức, không chỉ phân biệt "arXiv vs không phải arXiv".

**Nguồn — CHỐT 2026-11-24 (D-31):**

| Nguồn | Mức dự kiến | License | Ghi chú |
|---|---|---|---|
| **VOA Learning English** | dễ–vừa | public domain (US gov) | viết có kiểm soát độ khó; **nguồn dễ chính** |
| **arXiv (đã có)** | khó | arXiv perpetual | giữ nguyên 8 tài liệu |

**Đã bỏ:** Simple English Wikipedia / WikiHow (CC BY-SA, BY-NC-SA) — tránh rủi ro ShareAlike lan sang `model.joblib`; báo phổ thông có bản quyền hạn chế (chỉ dùng nội bộ).

**Mục tiêu số lượng:** ≥ 130 đoạn mỗi mức (3 mức ≈ 390+), tương đương quy mô D-17 nên vẫn train được LR.

**Reflow bắt buộc (D-31):** VOA là trang web, ranh giới đoạn khác PDF. Phải **reflow** các đoạn VOA về phân bố độ dài giống đoạn PDF (mục tiêu p50 ≈ 70 từ, p90 ≈ 181) và chạy qua **cùng một segmenter** dùng cho ingest. Không làm bước này thì train phân bố khác lúc suy luận → F1 đo được không nói gì về production.

**Quan trọng — kiểm soát biến chủ đề:** lớp dễ (VOA) và lớp khó (arXiv) khác nhau cả chủ đề lẫn độ khó → model có thể học "chủ đề" thay vì "câu chữ". Giảm thiểu: chọn bài VOA về **khoa học/công nghệ** gần chủ đề arXiv; **và** báo cáo F1 trên tập con **cùng chủ đề** để tách hiệu ứng.

- **DoD:** `data/sources.md` có thêm mục tài liệu dễ (nguồn, license, số đoạn, mức dự kiến); ≥ 130 đoạn/mức; có **kiểm tra chéo chủ đề** (so trùng từ khoá giữa lớp dễ và lớp khó).
- **Rủi ro:** nếu không kiểm soát chủ đề, F1 trên test có thể **cao giả tạo** — phải báo cáo cả F1 khi **kiểm soát chủ đề** (chỉ lấy đoạn cùng chủ đề).

### B6.1 — `difficulty.extract_features(text)`
- Tạo `backend/app/services/difficulty.py`, hàm thuần (không DB, không IO).
- Trả **6 đặc trưng đã đo là hiệu quả nhất** (D-23): `{n_words, words_per_sent, syl_per_word, poly_share, long6_share, ttr}`. Tách từ bằng regex hiện có để khớp cách đếm.
- Thêm `fk`/`fog` **chỉ để báo cáo đối chứng**, không đưa vào vector đặc trưng của LR (chúng tương quan cao với các đặc trưng trên, thêm vào không giúp).
- **DoD:** gọi trên 1 đoạn mẫu trả đủ 6 khóa; không import DB; chạy < 10 ms/đoạn.

### B6.2 — Đối chứng công thức (không còn là đường chính)
- Cài `flesch_kincaid_grade`, `gunning_fog` (tự viết, không cần `textstat` — chỉ ~10 dòng) để **báo cáo so sánh** với mô hình học.
- **Bỏ** AWL + wordfreq khỏi đường chính: đo được chúng **không giúp** (model tương quan âm với `rare_share`, r = −0.130).
- **DoD:** script `scripts/report_baselines.py` in bảng: Fog / FK / bề mặt+LR / **DeBERTa+LR** trên cùng tập test. TF-IDF+LR (0.835) chỉ ghi tham chiếu, không dùng.

### B6.3 — Chuẩn hoá + artifact
- `data/calibration/difficulty_v1.json`: bounds để chuẩn hoá đặc trưng bề mặt **trước khi** đưa vào LR (học từ 6 tài liệu train), cộng metadata version.
- `StandardScaler` phải **fit trên train và lưu trong `model.joblib`**, không fit lại lúc suy luận.
- **DoD:** xoá artifact → lỗi rõ ràng; script tái sinh byte-identical (trừ `created`).

### B6.12 — Train Logistic Regression (điểm quyết định chất lượng)
- Input: **`[embedding 384d ‖ 6 đặc trưng đã chuẩn hoá]`** cho 400 đoạn nhãn (D-23/D-32). Không TF-IDF.
- Train `LogisticRegression(multi_class="multinomial", C=1.0, max_iter=5000)`; chọn `C` bằng **group CV theo tài liệu** (chia theo đoạn, group = tài liệu — D-30).
- Lưu `data/calibration/model.joblib` (scaler + LR) — artifact có version.
- Báo cáo **bắt buộc** trong contract: F1 của Fog / FK / bề mặt+LR / DeBERTa+LR.
- **DoD:** macro-F1 ≥ 0.65 trên tập test **theo đoạn** (D-18, D-30); kiểm `r(score, n_words) < 0.15` và ablate `n_words` nếu vượt; nêu rõ nếu thấp hơn và đề xuất hướng.

### B6.13 — Đường suy luận
- `predict(paragraphs)`: lọc `is_prose` (B6.10) → embedding (B6.9) ‖ 6 đặc trưng (B6.1) → scaler + LR → `p_e,p_m,p_h` → áp **§4g** để ra `intrinsic_score`, `intrinsic_level`, `confidence`.
- **DoD:** 400 đoạn < 130 s CPU; tất định; `confidence` phản ánh đúng ca mơ hồ; score/level khớp §4g.

### B6.11 — Fallback
- Đường chính là `model.joblib` (deberta+LR). Nếu **không load được torch/model** → **LR huấn luyện riêng trên 6 đặc trưng bề mặt** (0.741, `model_used="surface+lr"`).
- Nếu cả hai không có → **Fog thô** + `confidence="low"`, `model_used="fog"`.
- `GET /api/health` báo `difficulty_backend: deberta+lr | surface+lr | fog`.
- **DoD:** xoá model/tắt mạng → vẫn chấm được, không 500, và báo đúng backend.

### B6.9 — DeBERTa embedding extractor (`app/services/difficulty_model.py`)
- `microsoft/deberta-v3-xsmall` **đóng băng** (`AutoModel`, không phải head classification); mean-pool có mask → vector 384.
- **Lazy-load**, `torch.set_num_threads` theo config, batch 16, cache theo `hash(text)`, `timeout`.
- `requirements.txt`: `torch` (CPU) + `transformers` + `sentencepiece` + `protobuf` (**bắt buộc** — thiếu 2 gói này tokenizer lỗi).
- Dockerfile tải trước weights vào layer.
- **DoD:** trích 1 đoạn trả vector 384; load lại không tải mạng; 400 đoạn < 130 s trên CPU 6 thread; tất định 2 lần chạy.

### B6.10 — Lọc đoạn không phải văn xuôi
- **Quy mô thật (đã đo lại):** chỉ **14/292 = 4.8%** block trong corpus là không phải văn xuôi (bảng số liệu, công thức rời). 95.2% là prose. → Đây là **việc nhỏ, không phải vấn đề lớn** như mục 4c mô tả ban đầu; tôi đã nói quá tầm quan trọng của nó.
- Vẫn cần làm vì: model cho **grade 2.77** cho đoạn rác `SFT 57.2 ± 1.7% …` → nếu không lọc, 4.8% đó bị tô **xanh (dễ)**, gây hiểu sai cho người đọc.
- Phát hiện: tỉ lệ ký tự chữ cái (< 0.55), mật độ số (> 0.22), mật độ ký hiệu (> 0.03), độ dài tối thiểu (< 15 từ); trả `is_prose: bool`.
- Đoạn `is_prose=false`: **không tô màu**, `intrinsic_level = NULL`, `confidence = na`.
- **DoD:** bắt đúng 14 đoạn rác đã đo; không loại nhầm đoạn văn xuôi (kiểm thủ công 20 đoạn).

### B6.6 — Tích hợp
- Gọi trong `app/services/ingest.py` sau B4 (đoạn + câu), ghi `intrinsic_score`, `intrinsic_level`, `intrinsic_confidence`, `model_used`. Trung vị tài liệu chỉ cần khi rơi vào nhánh Fog fallback.
- API `GET /api/documents/{id}/paragraphs` trả 4 trường trên + `is_prose` (đúng `docs/CONTRACTS/api.md`).
- Chọn top-60 để sinh content: **xếp theo `intrinsic_score` giảm dần**, bỏ đoạn `is_prose=false`.
- **DoD:** upload 1 PDF → mọi đoạn có điểm + mức; retry ingest không sinh điểm khác (tất định).

### B6.7 — Test
`backend/tests/test_difficulty.py`:
- golden: 5 đoạn cố định → điểm khớp fixture ±1e-6;
- biên: đoạn rỗng, 1 từ, toàn số/công thức, Unicode;
- độ dài: r(score, n_words) < 0.15 trên 292 đoạn;
- tất định: chạy 2 lần cùng kết quả.
- **DoD:** `pytest tests/test_difficulty.py` xanh; không phụ thuộc mạng.

### B6.8 — Contract
`docs/CONTRACTS/difficulty.md`: công thức, ý nghĩa 3 mức, artifact, quy tắc đổi version, ai được sửa.
- **DoD:** người C/D đọc xong biết dùng `intrinsic_score` mà không cần hỏi.

### B8.1 — Rubric & mẫu
- Rubric 3 mức (dễ/vừa/khó) theo **nỗ lực đọc câu chữ** — KHÔNG phải "tôi có hiểu chủ đề này không" (D-27, §0.1).
- **Câu hỏi neo cho người gán nhãn** (dặn nguyên văn): *"Chỉ nhìn câu chữ — bỏ qua việc bạn có biết lĩnh vực này hay không — đoạn này cần bao nhiêu nỗ lực để **đọc** hết và nắm được mạch câu?"*
  - **Dễ**: câu ngắn, từ thông dụng, mỗi câu một ý.
  - **Vừa**: câu dài vừa, có vài thuật ngữ nhưng mạch rõ.
  - **Khó**: câu dài nhiều mệnh đề lồng, nhiều thuật ngữ chưa định nghĩa, nhiều ký hiệu/công thức, phải đọc lại.
- **Cấm** dùng tiêu chí "tôi hiểu bài này" hay "chủ đề này quen với tôi" — đó là nghĩa B, ngoài phạm vi.
- Thêm cột `notes` bắt buộc khi chọn `khó` để phát hiện sớm nếu người gán đang chấm theo kiến thức nền.
- Lấy mẫu **phân tầng theo MỨC** (D-17 đã đổi): ~133 đoạn/mức × 3 mức = 400, trải trên nhiều tài liệu trong mỗi mức nguồn.
- **Test set (D-30): chia theo ĐOẠN, group theo tài liệu.** Toàn bộ đoạn của một tài liệu nằm gọn trong train **hoặc** test (không rò rỉ cùng tài liệu). Tỉ lệ ~80/20 đoạn theo tài liệu, **phân tầng sao cho test có đủ 3 mức**. Không còn ràng buộc "2 tài liệu test". Ghi `split` vào file nhãn.
- **DoD:** rubric + file mẫu khớp B0.5; pilot 20 đoạn có kappa thử ≥ 0.5 trước khi gán toàn bộ.

### B8.2 — Gán nhãn & kappa (2 người độc lập)
- Mỗi người ghi `data/labels/labels_<annotator>.csv` (`paragraph_id,label,annotator,split,notes`).
- Tính Cohen's kappa (3 mức); nếu < 0.6 → họp adjudication, chỉnh rubric, gán lại.
- **DoD:** kappa ≥ 0.6 + báo cáo adjudication; nhãn cuối đóng băng.

### B8.3 — `scripts/eval_f1.py`
- Đọc nhãn test (chia theo đoạn, group theo tài liệu — D-30), chạy `difficulty` trên đúng các đoạn đó, in precision/recall/F1 từng mức + macro + ma trận nhầm lẫn + bootstrap CI 1000. Báo cáo thêm F1 **theo từng tài liệu test**.
- Ghi `docs/REPORT_OUTLINE.md` phần kết quả.
- **DoD:** in bảng đầy đủ; chạy < 30 s; không cần DB (đọc PDF trực tiếp từ `data/raw/`).

### B8.4 — CI
- Job chạy `eval_f1.py` với file nhãn đóng băng, fail nếu macro-F1 < 0.65.
- **DoD:** CI đỏ khi hạ ngưỡng giả tạo; xanh ở cấu hình chốt.

## 8. Thứ tự & phụ thuộc

```
B8.1 ─► B8.0 ─► B8.2 ─┐
                       ├─► B6.12 ─► B6.13 ─► B6.6 ─► B6.7 ─► B8.3 ─► B8.4
B6.1 ─► B6.3 ─────────┤        ▲        ▲
B6.1 ─► B6.10 ─────────┘        │        │
B6.1 ─► B6.9 ───────────────────┘        │
B6.1 ─► B6.11 (fallback) ────────────────┘
A1 (schema, thêm intrinsic_confidence/model_used) ─► B6.6
B4 (đoạn/câu) ──────────────────────────────────────► B6.6
```

Chạy **song song được ngay**: B6.1, B6.3, B6.10, B6.9, B6.11 (module thuần, chỉ cần `data/raw/`), đồng thời B8.1 + B8.0 (rubric + thu tài liệu). B6.12 chờ nhãn (B8.2) + embedding (B6.9). Chỉ B6.6 cần A1 + B4.

**Đường găng:** B8.1 → B8.0 (thu VOA + reflow) → B8.2 (gán 400 nhãn, 2 người) → B6.12. **Bắt đầu B8.1/B8.0 ngay tuần 1**; rubric và thu tài liệu không cần B4. Id tạm theo `docNN:ordinal` rồi map khi B4 xong.

## 9. Kiểm chứng

```bash
cd backend
pytest tests/test_difficulty.py -q
python scripts/build_calibration.py --check      # artifact tái sinh khớp
python scripts/eval_f1.py --labels data/labels/labels_final.csv   # in F1 + CI
ruff check . && black --check .
```

**Tiêu chí nghiệm thu slice (Definition of Done):** *(theo D-23/D-32/D-30/D-31)*
1. Mọi đoạn văn xuôi có `intrinsic_score` ∈ [0,1], `intrinsic_level` ∈ 3 mức, `intrinsic_confidence`, `model_used` — đúng **§4g**.
2. `level == argmax` và `score` nhất quán dấu với `p_h − p_e`; điểm **không** phụ thuộc độ dài (r < 0.15 hoặc đã ablate `n_words`).
3. **macro-F1 ≥ 0.65 trên tập test chia theo ĐOẠN, group theo tài liệu** (D-18/D-30) + bootstrap CI + ma trận nhầm lẫn + F1 theo từng tài liệu test.
4. Tất định: cùng PDF → cùng điểm qua các lần chạy/retry.
5. `docs/CONTRACTS/difficulty.md` + `docs/DECISIONS.md` (D-14…D-31) khớp code.
6. **Báo cáo đủ 4 baseline** (Fog / FK / bề mặt+LR / DeBERTa+LR) trên cùng tập test — chứng minh giá trị từng thành phần. TF-IDF+LR (0.835) chỉ ghi tham chiếu, **không dùng**.
7. **Đoạn không phải văn xuôi không bị tô màu** (B6.10), `is_prose=false` ⇒ các trường điểm NULL/`na`.
8. **Hai đường fallback chạy được**: mất torch/model → bề mặt+LR (0.741); mất cả hai → Fog + `confidence="low"`; `/api/health` báo đúng backend.
9. **Báo cáo nêu rõ hạn chế**: (a) 0.945 là trên OneStopEnglish khác miền, kỳ vọng thật 0.75–0.85; (b) model chủ yếu học lại FK (r=0.916) và nghịch dấu với `rare_share` (r=−0.130); (c) đoạn >512 token bị cắt (6/292); (d) F1 trên tập con cùng chủ đề.

## 9b. Kỳ vọng chất lượng — nói trước để không vỡ mộng

> Đường triển khai là **DeBERTa + bề mặt + LR (D-32)**.

| Tập đánh giá | macro-F1 kỳ vọng | Trạng thái |
|---|---|---|
| OneStopEnglish — DeBERTa+LR (đã đo) | **0.945** (min 0.906) | ✅ vượt 0.65 |
| OneStopEnglish — bề mặt+LR (đã đo) | *0.741* | fallback |
| OneStopEnglish — TF-IDF+LR (đã đo, **bị loại**) | *0.835* | tham chiếu |
| 400 đoạn nhãn của nhóm (chưa có) | **0.75 – 0.85** (D-24) | ⚠️ cần đo thật |
| Nếu rơi xuống dưới 0.65 | chuyển fine-tune hoặc ranking (§4e) | 🔻 |

## 10. Rủi ro

| Rủi ro | Giảm thiểu |
|---|---|
| Nhãn người lệch rubric → F1 thấp giả tạo | Pilot 20 đoạn + hiệu chỉnh rubric trước khi gán 400; kappa ≥ 0.6 |
| Đoạn ngắn chiếm 23% làm nhiễu | `confidence=low` khi `n_words<25` (§4g); embedding giúp giảm nhiễu so với FK thuần |
| PDF người dùng quá khác corpus (văn học, pháp lý) | Thang tuyệt đối đã kiểm khái quát hoá (3.4); vẫn ghi hạn chế trong báo cáo |
| Fit quá khớp (400 đoạn) | Group split theo tài liệu (D-30); báo cáo F1 theo từng tài liệu test, không chỉ macro |
| `textstat`/`wordfreq` đổi hành vi giữa version | Pin version; golden test chặn hồi quy |
| Ổ C: đã hết dung lượng (0 GB) trên máy hiện tại | Cache HF/pip sang ổ D (đã làm khi đo); build Docker cần chỗ trên ổ chứa Docker |
| **torch + weights nặng (~1.1 GB image, tải lần đầu)** | **Đã chấp nhận** (D-32); lazy-load + layer Docker tải trước weights; fallback bề mặt khi thiếu |
| **Model cho điểm thấp cho đoạn rác/công thức** | B6.10 lọc `is_prose` trước khi chấm; đoạn không phải văn xuôi → không tô màu |
| **Model chỉ học lại FK (r=0.916) nên không "thông minh" hơn** | Không hứa quá; báo cáo trung thực cả r model↔FK và model↔công thức (0.690) |
| **Đoạn > 512 token bị cắt (6/292)** | Chia đoạn dài hoặc ghi `confidence="low"`; không im lặng cắt |

## 11. Ngoài phạm vi — bàn giao cho phần thích ứng (C3/C4)

Slice này **chỉ** trả lời "đoạn này khó đọc **theo văn bản**". Nó **không** quyết định khi nào bật popup.

- Đầu ra bàn giao: `paragraphs.intrinsic_score`, `intrinsic_level`, `confidence` (qua API).
- C3 (dwell) + C4 (scoring tín hiệu) dùng điểm này **như một prior**, cộng với tín hiệu hành vi để ra điểm "khó hiểu". Ngưỡng popup 3–8 vẫn thuộc C4.
- Không đụng tới: `events`, `scoring.py`, `threshold` của user, UI popup.
