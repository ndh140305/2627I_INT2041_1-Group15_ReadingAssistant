# Rubric gán nhãn độ khó — 1 người gán (NHÁP)

> **Trạng thái: NHÁP, chờ nhóm duyệt.** Rubric này thay cho quy trình 2 người gán
> (B0.5, D-17, `data/labels/HUONG_DAN_GAN_NHAN.md` mục 4–5) theo quyết định mới của
> nhóm: **chỉ TV2 gán nhãn; nhãn của TV2 là nhãn vàng**. Quyết định này cần được ghi
> vào `docs/DECISIONS.md` (đề xuất ở cuối file) trước khi bắt đầu gán.
> Nguồn: D-27 (định nghĩa "khó"), D-30 (chia train/test), rubric B8.1.

## 1. File và cách làm

| File | Nội dung |
|---|---|
| `data/labels/labels_TV2.csv` | File gán chính. Cột `paragraph_id,label,annotator,split,notes,text`. Chỉ có đoạn văn xuôi, **đã xáo trộn** (seed cố định). Điền `label` và `notes`, **không sửa** các cột khác. |
| `data/labels/recheck_TV2.csv` | ~10% đoạn của file chính, chọn ngẫu nhiên theo từng tài liệu. Gán lại **sau ít nhất 3 ngày**, không mở file chính khi gán. |
| `data/labels/paragraphs_eval.jsonl` | Bảng tra: mọi đoạn (kể cả không phải văn xuôi), trang, `text_sha1`. Không cần mở khi gán. |

Tạo lại các file (từ `backend/`, **không** ghi đè file đã có nhãn trừ khi có `--overwrite`):

```
python scripts/export_label_sheet.py --max-pages 8
```

Mở bằng Excel: file là UTF-8 có BOM. Khi lưu, chọn lại **CSV UTF-8**, không chọn "CSV (Comma delimited)"
vì Excel sẽ đổi sang bảng mã khác và làm hỏng chữ tiếng Việt trong `notes`.

**Giữ nguyên extractor trong lúc gán.** `paragraph_id` là số thứ tự đoạn do
extractor/segmenter sinh ra. Đổi `extract.py`/`segment.py` có thể làm lệch id.
`text_sha1` trong `paragraphs_eval.jsonl` dùng để phát hiện việc này trước khi train.

## 2. Định nghĩa (D-27)

Chỉ chấm **(A) khó đọc bề mặt**. Không chấm (B) khó vì thiếu kiến thức nền.

**Câu hỏi neo — đọc lại đầu mỗi phiên:**

> *"Chỉ nhìn câu chữ — bỏ qua việc tôi có biết lĩnh vực này hay không — đoạn này cần
> bao nhiêu nỗ lực để **đọc** hết và nắm được mạch câu?"*

| `label` | Mức | Mô tả |
|---|---|---|
| `1` | easy | Câu ngắn, từ thông dụng, mỗi câu một ý. Đọc một lượt là nắm được mạch. Có thể có tên riêng hoặc số liệu, nhưng không cần dừng lại để giải mã. |
| `2` | medium | Câu dài vừa, có vài thuật ngữ hoặc ký hiệu, nhưng mạch rõ: biết câu nào nói gì và các câu nối với nhau ra sao mà không phải đọc lại. |
| `3` | hard | Phải **đọc lại** ít nhất một câu để gỡ cấu trúc, **hoặc** mật độ thuật ngữ/ký hiệu chưa định nghĩa cao đến mức phải giữ nhiều thứ trong đầu cùng lúc: mệnh đề lồng, công thức hoặc ký hiệu xen trong câu, chuỗi so sánh nhiều số liệu. |

## 3. Quy tắc biên

Không có người thứ hai để đối chiếu, nên các ca khó quyết phải xử lý **theo luật cố
định**, không theo cảm giác từng hôm.

**Thứ tự quyết định cho mỗi đoạn:**

1. **Có phải văn xuôi không?** Bảng, danh mục tham khảo, công thức rời, chú thích hình,
   chuỗi nhãn trục/ô bảng bị dàn thành chữ, prompt hoặc code → **để trống `label`**,
   ghi `notes=khong_phai_van_xuoi`. Đoạn lẫn nửa văn xuôi nửa bảng: nếu hơn một nửa
   số từ là bảng/danh mục thì cũng để trống.
2. **Có câu nào phải đọc lại mới hiểu cấu trúc không?** Có → `3`.
3. **Có ít nhất một thuật ngữ/ký hiệu/viết tắt chưa định nghĩa trong đoạn khiến bạn
   phải chậm lại không?** Không → `1`. Có → sang bước 4.
4. **Mạch câu vẫn rõ dù có các thuật ngữ đó?** Rõ → `2`. Phải giữ nhiều ký hiệu, số
   liệu hoặc mệnh đề cùng lúc mới theo được → `3`.

**Khi phân vân giữa hai mức:**

| Phân vân | Chọn | Điều kiện |
|---|---|---|
| 1 hay 2 | `2` | Có ít nhất một từ chuyên ngành hoặc viết tắt mà người đọc phổ thông phải dừng lại. |
| 1 hay 2 | `1` | Từ khó duy nhất là tên riêng (tên người, tên tổ chức, tên phương pháp) và câu vẫn ngắn, đơn. |
| 2 hay 3 | `3` | Chỉ khi bạn **thật sự** đọc lại một câu, hoặc đếm được từ 3 thuật ngữ/ký hiệu chưa định nghĩa trở lên trong **cùng một câu**. |
| 2 hay 3 | `2` | Mọi trường hợp còn lại. Mặc định nghiêng về mức thấp hơn để mức 3 không bị phình. |

**Những thứ KHÔNG được dùng làm lý do:**

- "Tôi hiểu / không hiểu nội dung", "chủ đề quen / lạ" → đó là (B), không chấm.
- "Bài arXiv nên chắc khó", hoặc nhìn mã `docNN` để đoán → chấm đoạn trước mặt.
- **Độ dài đoạn tự nó.** Đoạn dài gồm nhiều câu ngắn, rõ vẫn có thể là `1`; đoạn ngắn
  có một câu lồng ba mệnh đề vẫn có thể là `3`.
- **Số liệu tự nó.** Một câu báo một kết quả ("đạt 95,7%") không làm đoạn khó. Chỉ tính
  khi phải so sánh nhiều số trong cùng một câu mới theo được ý.
- Cột `split`: không để biết đoạn ở train hay test ảnh hưởng tới nhãn.

**Trường hợp đặc biệt:**

- Đoạn bị cắt giữa câu (do ngắt trang/cột): chấm phần đang có, ghi `notes=bi_cat`.
- Lỗi trích xuất làm vỡ từ (dấu, gạch nối, ký hiệu lạ): **không** tính là khó. Chấm như
  khi chữ hiển thị đúng; nếu vỡ nặng tới mức không đọc được, để trống và ghi
  `notes=loi_trich_xuat`.
- `notes` **bắt buộc khi `label=3`**: ghi lý do theo câu chữ, ví dụ "đọc lại câu 2; 4 ký
  hiệu chưa định nghĩa". Lý do kiểu "chủ đề lạ" là dấu hiệu đang chấm sai (B).

## 4. Ví dụ (ỨNG VIÊN — TV2 xác nhận hoặc thay)

Các đoạn dưới đây **chưa phải nhãn**. Chúng được chọn làm ứng viên bằng chỉ số Gunning
Fog (thấp / giữa / cao), không phải bằng phán đoán độ khó, và lấy từ **trang > 8**
của các bài arXiv, tức nằm **ngoài** file gán nhãn, để ví dụ không làm lệch chính
những đoạn sẽ gán. Arxiv hầu như không có đoạn dễ, nên một ứng viên mức 1 lấy từ bài
VOA Learning English (public domain, D-31) trong `data/raw_easy/`. TV2 đọc từng đoạn,
xác nhận mức theo mục 3, hoặc thay bằng đoạn khác; ghi lý do một dòng dưới mỗi ví dụ.
Trích dẫn đã sửa lỗi trích xuất cho dễ đọc (gạch nối bị mất, chỉ số dưới như `z_{t−1}`);
bản gốc nằm trong `paragraphs_eval.jsonl` theo id.

### Mức 1 — easy (ứng viên)

**E1 — `voa01` (Wilbur and Orville Wright), đoạn 5, Fog 10,4**

> Today, the Wright brothers' first airplane is in the Air and Space Museum in
> Washington, D.C. Visitors to the museum can look at the Wright brothers' small plane.
> Then they can walk to another area and see space vehicles and a rock collected from
> the moon. The world has changed a lot since Wilbur and Orville Wright began the
> modern age of flight over one hundred years ago.

Lý do dự kiến: câu đơn, từ thông dụng, chỉ có tên riêng. *TV2 xác nhận: …*

**E2 — `doc02:p367` (trang 20), Fog 8,9**

> Table 8 groups the ten tasks by where their targets lie. The targets of alphabet
> soup, butter, chocolate pudding, ketchup, and milk lie closest to the mount, 0.28 m in
> front of the shoulder and 0.28–0.34 m below it, where the grasp holds a shoulder joint
> at its limit. The other five lie a further 0.21 m to the side.

Lý do dự kiến: ba câu, câu dài nhất là một danh sách đồ vật, gần như không có thuật
ngữ. Có "mount", "joint at its limit": nếu TV2 thấy phải dừng ở đây thì theo mục 3
là `2`. *TV2 xác nhận: …*

### Mức 2 — medium (ứng viên)

**M1 — `doc02:p433` (trang 24), Fog 11,6**

> Equation 2 clips the reference at the joint bounds. A joint that holds a goal near
> its bound against gravity needs a reference beyond the goal configuration, which a
> hard clip at the bound forbids. On hardware we relax the clip by 2° while the measured
> joint is still inside the bound. Once the measured joint reaches the bound, no further
> outward step is accepted, so the joint itself never exceeds it.

Lý do dự kiến: nhiều thuật ngữ (reference, joint bounds, goal configuration) nhưng mỗi
câu một ý, mạch nguyên nhân → cách xử lý rõ. *TV2 xác nhận: …*

**M2 — `doc02:p187` (trang 9), Fog 13,2**

> The reward ablations distinguish entering the tolerance from final-window containment.
> Without the dwell reward, the arm enters the tolerance about as fast but leaves it more
> often before the attempt ends. Among tasks that enter the tolerance, 7.8% are not held
> throughout the final second, against 2.4% with dwell. Removing the progress rewards
> reduces strict success by 1.8 points. These results support rewarding both progress
> and sustained accuracy.

Lý do dự kiến: thuật ngữ chưa định nghĩa (ablation, dwell reward, final-window
containment) nhưng câu ngắn, có so sánh hai số trong một câu. *TV2 xác nhận: …*

### Mức 3 — hard (ứng viên)

**H1 — `doc02:p301` (trang 18), Fog 16,1**

> Table 7 lists the full results of the component ablations in Section 5.1.2. Removing
> command-state feedback deletes its seven channels from the 54-dimensional observation.
> The measured-joint anchor uses the same 47 dimensions and replaces the anchor z_{t−1}
> in Equation 2 with q_t, so the comparison between the two isolates the anchor. Removing
> the fine pose channels leaves 48 dimensions. Removing channels shrinks the input layer,
> while hidden widths and training budgets stay fixed. Removing the progress group
> disables the improvement, potential-shaping, and backslide rewards but keeps the
> running-best observation, and removing dwell sets only its reward weight to zero.

Lý do dự kiến: phải giữ nhiều con số chiều và ký hiệu (z_{t−1}, q_t) cùng lúc; câu 3
phải đọc lại để thấy "the two" là gì. *TV2 xác nhận: …*

**H2 — `doc03:p118` (trang 10), Fog 16,1**

> With fixed 4–8 Hz cutoffs and full-epoch forward–backward filtering, theta mean MACE
> was 19.81° for order 1, 12.57° for order 2, 13.37° for order 3 and 15.00° for order 4
> (Figure 3). Relative to order 1, orders 2–4 reduced mean MACE by 7.24° (adjusted CI
> 6.06–8.24°), 6.44° (adjusted CI 4.60–8.04°) and 4.81° (adjusted CI 2.72–6.61°),
> respectively (all Holm-adjusted p < 0.001). Exact sign-test checks also supported all
> three advantages (all adjusted p < 0.001).

Lý do dự kiến: chuỗi so sánh nhiều số trong cùng câu, "respectively" bắt ghép cặp lại,
viết tắt chưa định nghĩa (MACE, CI). *TV2 xác nhận: …*

## 5. Quy trình cho một người gán

1. **Pilot 20 đoạn đầu** của `labels_TV2.csv`. Sau đó đọc lại rubric, ghi vào mục 6 mọi
   luật mới phải thêm. Nếu thêm luật, **gán lại 20 đoạn pilot** theo luật mới.
2. **Gán phần còn lại** theo thứ tự trong file (đã xáo trộn), mỗi phiên **≤ 50 đoạn**,
   đọc câu hỏi neo ở đầu phiên. Không mở kết quả mô hình, Fog hay
   `paragraphs_eval.jsonl` trong lúc gán.
3. **Gán lại** `recheck_TV2.csv` sau **ít nhất 3 ngày** kể từ khi gán xong các đoạn đó,
   không mở `labels_TV2.csv`.
4. **Đo độ nhất quán của chính mình** (từ `backend/`):

   ```
   python scripts/label_agreement.py kappa ../data/labels/recheck_TV2.csv \
       ../data/labels/labels_TV2.csv --first <số dòng recheck> \
       --disagreements ../data/labels/recheck_diff.csv
   ```

   Báo cáo kappa và ma trận lệch. **Đề xuất (chờ nhóm chốt):** kappa ≥ 0,6. Thấp hơn
   thì xem các đoạn lệch, sửa luật ở mục 3, ghi vào mục 6, rồi gán lại các đoạn chịu
   ảnh hưởng. **Không** sửa nhãn trong file chính để kappa cao lên.
   Nhãn cuối của đoạn lệch vẫn lấy từ `labels_TV2.csv` (lần gán đầu), trừ khi đã sửa
   luật và gán lại có ghi lý do.
5. **Đóng băng:** sau bước 4, không sửa nhãn nữa. Mọi thay đổi sau đó phải có commit riêng
   kèm lý do.

## 6. Nhật ký thay đổi rubric

| Ngày | Thay đổi | Lý do | Các đoạn gán lại |
|---|---|---|---|
| | | | |

## 7. Hạn chế phải ghi trong báo cáo

- **Một người gán:** không có kappa giữa hai người. Độ tin cậy chỉ đo bằng gán lại ~10%
  (nhất quán của chính người gán), không đo được thiên lệch cá nhân.
- Corpus của file này chỉ gồm 8 bài arXiv, 8 trang đầu mỗi bài (210 đoạn văn xuôi).
  Con số này dưới mục tiêu 400 đoạn (D-17) và thiếu lớp dễ (D-26). Việc thêm đoạn VOA
  vào file gán vẫn chưa làm.

---

## Đề xuất sửa tài liệu (để mở PR cho nhóm duyệt — chưa áp dụng)

### `docs/DECISIONS.md` — thêm dòng mới

ID `D-14` đã được dùng ("Chuẩn hoá điểm khó"), nên đề xuất dùng **D-40**:

```
| **D-40** | **Một người gán nhãn (TV2)** | Chỉ **TV2** gán nhãn độ khó; nhãn của TV2 là **nhãn vàng**. Không có TV3, không tính kappa giữa hai người, không họp adjudication. Độ tin cậy đo bằng **gán lại ~10%** đoạn (chọn ngẫu nhiên, phân tầng theo tài liệu, seed cố định) sau ≥ 3 ngày, báo cáo kappa nội người gán + ma trận lệch. Rubric: `docs/labels_rubric.md`. File: `data/labels/labels_TV2.csv`, `recheck_TV2.csv`, `paragraphs_eval.jsonl`. Thay phần "2 người gán độc lập, kappa ≥ 0.6" của **D-17** và `annotator ∈ {TV2,TV3}` của **B0.5**. Báo cáo phải ghi **hạn chế**: không có kappa giữa hai người. | Nhóm chỉ còn một người có thời gian gán nhãn. Gán lại một phần vẫn bắt được nhãn dao động theo ngày/tâm trạng; không bắt được thiên lệch cố định của một người, nên ghi là hạn chế thay vì bỏ qua. |
```

Và sửa D-17, cột "Chi tiết", để không mâu thuẫn:

```
… 2 người gán độc lập, kappa ≥ 0.6, … → … ~~2 người gán độc lập, kappa ≥ 0.6~~ (thay bởi D-40: 1 người gán + gán lại 10%), …
```

### `docs/BOOTSTRAP_TASKS.md` — thay mục B0.5

```
## B0.5 — Eval set & nhãn (chỉ offline, không vào DB runtime)

**Vì sao:** phục vụ báo cáo F1; **cấm** đưa nhãn người vào bảng runtime.

- Giữ 8 tài liệu + nhãn làm eval set; chia train/test **theo tài liệu** (cột "Tập" của
  `data/sources.md`; quy tắc chia theo D-30).
- **1 người gán nhãn (TV2)** (D-40); độ tin cậy đo bằng **gán lại 10%** đoạn
  (`recheck_TV2.csv`); **không có kappa giữa 2 người — ghi là hạn chế** trong báo cáo.
- File nhãn: `data/labels/labels_TV2.csv`, cột `paragraph_id,label,annotator,split,notes,text`
  (UTF-8 có BOM để mở bằng Excel; `text` để CI chấm được khi không có PDF).
- `label ∈ {1,2,3}` (= easy/medium/hard); `annotator = TV2`.
- Id ổn định `docNN:pNNN` / `docNN:pNNN:sNN` trong file; map sang UUID khi nạp DB.
- Sinh file: `backend/scripts/export_label_sheet.py`; rubric: `docs/labels_rubric.md`.
```
