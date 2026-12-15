# Hướng dẫn gán nhãn độ khó (B8.1–B8.2)

Nguồn chuẩn: `plan/difficulty-subsystem.md` mục 7 (B8.0–B8.4) và `docs/DECISIONS.md`
(D-17, D-27, D-30, D-31). File này chỉ gom lại thành quy trình làm việc; khi hai
nơi lệch nhau, **plan và DECISIONS thắng**.

## 1. Mục đích

Nhãn người là thứ duy nhất để train mô hình độ khó và đo macro-F1 ≥ 0.65 (D-18).
Không có nhãn thì hệ thống chỉ chạy tầng dự phòng Fog (`confidence="low"`).

**Bắt buộc là nhãn NGƯỜI, hai người gán độc lập (D-17).** Không dùng làm nhãn:

- `backend/scripts/build_labels.py`: sinh nhãn "annotator A/B" bằng **luật trên
  đặc trưng bề mặt**. Đó là máy đoán, không phải người; dùng nó để train rồi đo
  thì F1 chỉ đo xem mô hình bắt chước luật giỏi đến đâu.
- `backend/scripts/extract_for_labeling.py` + `merge_llm_labels.py`: nhãn do LLM gán.
- File `labels_consensus_text.csv` (nhãn đồng thuận LLM) mà CI cũ trỏ tới.

## 2. Định nghĩa "khó" (D-27)

Chỉ đo **(A) khó đọc bề mặt**: nỗ lực để đọc hết câu chữ và nắm được mạch câu.
**Không** đo (B) khó vì thiếu kiến thức nền.

**Câu hỏi neo — đọc lại trước mỗi phiên gán:**

> *"Chỉ nhìn câu chữ — bỏ qua việc bạn có biết lĩnh vực này hay không — đoạn này
> cần bao nhiêu nỗ lực để **đọc** hết và nắm được mạch câu?"*

| Nhãn | `label` | Mô tả (nguyên văn rubric B8.1) |
|---|---|---|
| Dễ | `1` | Câu ngắn, từ thông dụng, mỗi câu một ý. |
| Vừa | `2` | Câu dài vừa, có vài thuật ngữ nhưng mạch rõ. |
| Khó | `3` | Câu dài nhiều mệnh đề lồng, nhiều thuật ngữ chưa định nghĩa, nhiều ký hiệu/công thức, phải đọc lại. |

**Cấm** dùng các lý do sau:

- "Tôi hiểu / không hiểu bài này."
- "Chủ đề này quen / lạ với tôi."
- "Đây là bài arXiv nên chắc khó" — nguồn tài liệu không phải tiêu chí; chấm đoạn
  trước mặt, không chấm cả bài.

Mẹo: nếu hai đoạn cùng cấu trúc câu và mật độ thuật ngữ nhưng một đoạn về lĩnh vực
bạn quen, chúng phải cùng nhãn.

## 3. Dữ liệu cần gán

- **Số lượng:** 400 đoạn, **phân tầng theo mức** (~133 đoạn/mức dự kiến), trải
  trên nhiều tài liệu trong mỗi nguồn (D-17).
- **Nguồn (D-31):** 8 bài arXiv trong `data/raw/` (lớp khó) + bài **VOA Learning
  English** (public domain) cho lớp dễ–vừa. **Không** dùng Simple Wikipedia,
  WikiHow, báo phổ thông (vướng license).
- **VOA phải reflow** về độ dài đoạn giống PDF (p50 ≈ 70 từ, p90 ≈ 181 từ) và đi
  qua **cùng segmenter** với ingest, rồi mới đưa đi gán (B8.0).
- **Ưu tiên bài VOA về khoa học/công nghệ** để lớp dễ và lớp khó không khác nhau
  chỉ vì chủ đề.
- Người gán **không được biết** mức dự kiến của nguồn, và các đoạn phải được
  **trộn ngẫu nhiên** (không xếp theo tài liệu) để tránh chấm theo quán tính.
- Đoạn không phải văn xuôi (bảng, công thức rời, danh mục tham khảo, caption)
  không đưa vào mẫu. Nếu lọt vào, **để trống `label`** và ghi `notes=khong_phai_van_xuoi`.

## 4. File nhãn

Mỗi người một file riêng, **không xem file của người kia** cho tới bước đối chiếu:

```
data/labels/labels_<annotator>.csv      # vd labels_TV2.csv, labels_TV3.csv
```

Mỗi người nhận một bản sao `sheet_blank.csv` (mục 5), lưu thành file của mình và
điền hai cột `label`, `notes` (cùng `annotator`). Cột `split` **không** có trong
file của người gán; `label_agreement.py merge` điền nó từ manifest vào file cuối.

| Cột | Giá trị | Ghi chú |
|---|---|---|
| `paragraph_id` | `docNN:pNNN` | Id ổn định, vd `doc03:p017`; tài liệu VOA đặt mã riêng (vd `voa01:p004`) |
| `label` | `1`, `2`, `3` | Dễ / Vừa / Khó; `eval_f1.py` cũng nhận `easy/medium/hard` |
| `annotator` | mã người gán | vd `TV2`, `TV3` |
| `split` | `train` / `test` | Chỉ có trong file cuối `labels_human.csv`, lấy từ manifest (mục 6) |
| `notes` | chữ tự do | **Bắt buộc khi `label=3`**: ghi lý do theo câu chữ, vd "3 mệnh đề lồng, 4 thuật ngữ chưa định nghĩa" |
| `text` | nội dung đoạn | Có sẵn trong file mẫu, không sửa. CI không có PDF gốc (`data/raw` bị gitignore), nên file cuối **phải có `text`** thì cổng F1 mới chạy được |

`notes` cho nhãn khó giúp phát hiện sớm người gán đang chấm theo kiến thức nền:
lý do kiểu "chủ đề lạ" là dấu hiệu sai rubric.

## 5. Quy trình

1. **Chuẩn bị:** thu VOA + reflow (B8.0), lưu mỗi bài thành
   `data/raw_easy/voaNN_<tên>.txt` (mỗi đoạn cách nhau một dòng trống). Lấy mẫu
   (chạy trong `backend/`):

   ```
   python scripts/sample_for_labeling.py ../data/raw ../data/raw_easy \
       --quota doc=133 --quota voa=267 --out ../data/labels/_sample
   ```

   Script chỉ chọn đoạn văn xuôi, rải đều trên các tài liệu của mỗi nguồn, trộn
   ngẫu nhiên, chia train/test theo tài liệu, rồi ghi:
   - `sheet_blank.csv`: file trống cho người gán (không có nguồn, không có split);
   - `sample_manifest.csv`: bảng tra nguồn/split, người chuẩn bị giữ.

   Quota theo **nguồn** vì mức thật chưa biết trước khi gán: arXiv dự kiến khó,
   VOA dự kiến dễ–vừa, nên VOA cần khoảng gấp đôi. Giữ nguyên `--seed` để lấy
   lại đúng mẫu cũ.
2. **Pilot 20 đoạn:** hai người gán độc lập 20 dòng đầu của file. Tính Cohen's kappa:

   ```
   python scripts/label_agreement.py kappa ../data/labels/labels_TV2.csv \
       ../data/labels/labels_TV3.csv --first 20 --min-kappa 0.5
   ```

   - kappa **≥ 0.5** → gán tiếp.
   - kappa < 0.5 → hai người cùng xem các đoạn lệch, chỉnh cách hiểu rubric
     (ghi lại thay đổi), gán lại pilot.
3. **Gán toàn bộ 400 đoạn**, độc lập. Nên chia nhiều phiên ngắn (≤ 50 đoạn/phiên),
   đọc lại câu hỏi neo đầu mỗi phiên.
4. **Tính kappa trên 400 đoạn**, xuất danh sách đoạn lệch:

   ```
   python scripts/label_agreement.py kappa ../data/labels/labels_TV2.csv \
       ../data/labels/labels_TV3.csv --min-kappa 0.6 \
       --disagreements ../data/labels/to_adjudicate.csv
   ```

   Script còn báo các đoạn nhãn 3 thiếu `notes` của từng người.
   - kappa **≥ 0.6** → sang bước 5.
   - kappa < 0.6 → họp đối chiếu (adjudication), chỉnh rubric, gán lại (B8.2).
5. **Đối chiếu:** mở `to_adjudicate.csv` (có sẵn `label_a`, `label_b`). Với mỗi
   đoạn, hai người thảo luận dựa trên câu chữ và điền **một** nhãn vào cột `label`
   (hoặc để trống `label` và ghi lý do loại vào `notes`, vd `khong_phai_van_xuoi`). Ghi biên bản: số đoạn lệch, ma trận lệch, các
   quy tắc đã thống nhất thêm.
6. **Đóng băng** nhãn cuối:

   ```
   python scripts/label_agreement.py merge ../data/labels/labels_TV2.csv \
       ../data/labels/labels_TV3.csv --adjudicated ../data/labels/to_adjudicate.csv \
       --manifest ../data/labels/_sample/sample_manifest.csv \
       --out ../data/labels/labels_human.csv
   ```

   Script từ chối chạy nếu còn đoạn lệch chưa chốt, và cảnh báo nếu tập test
   thiếu một mức nào đó (khi đó phải chia lại split trước khi đóng băng). Đây là file cổng F1 trong CI đọc; khi file này được commit, CI tự chạy
   `eval_f1.py` và **chặn nếu macro-F1 < 0.65**. Sau khi đóng băng không sửa nhãn
   để "kéo" F1 lên.

## 6. Chia train / test (D-30)

- Nhãn ở mức đoạn, nhưng **mọi đoạn của một tài liệu nằm gọn trong train hoặc
  test**, không chia đôi một tài liệu (tránh rò rỉ).
- Khoảng **80/20** theo tài liệu, chọn tài liệu sao cho **test có đủ cả 3 mức**.
- `sample_for_labeling.py` chia sẵn (mỗi nguồn có ít nhất một tài liệu ở test);
  người gán không biết đoạn thuộc tập nào. Đủ 3 **mức** ở test chỉ kiểm được sau
  khi gán: `label_agreement.py merge` báo nếu thiếu.

## 7. Sau khi có nhãn

- Train LR trên `[embedding 384d ‖ 6 đặc trưng]` → `data/calibration/model.joblib`
  (B6.12); và LR riêng trên 6 đặc trưng cho tầng `surface+lr`.
- Chạy `backend/scripts/eval_f1.py --labels ../data/labels/labels_human.csv`, báo
  cáo F1 của Fog / FK / bề mặt+LR / DeBERTa+LR, F1 theo từng tài liệu test, và
  F1 trên tập con **cùng chủ đề** (B8.0).
- Kiểm `r(intrinsic_score, n_words) < 0.15`.
- Chốt cách đưa `model.joblib` vào CI trước khi commit `labels_human.csv`, nếu
  không CI sẽ chấm bằng Fog (~0.585) và đỏ.

## 8. Việc còn thiếu trước khi bắt đầu

| Việc | Trạng thái |
|---|---|
| Thu bài VOA + reflow + ghi `data/sources.md` (B8.0) | chưa có |
| Script lấy mẫu, trộn ngẫu nhiên, chia `split`, xuất file mẫu | `backend/scripts/sample_for_labeling.py` |
| Script tính Cohen's kappa, liệt kê đoạn lệch, gộp nhãn cuối | `backend/scripts/label_agreement.py` |
| Phân công 2 người gán | B0.5 ghi `TV2`, `TV3` — cần nhóm xác nhận |

Lưu ý: B0.5 và D-17 còn ghi "chia 6 train / 2 test theo tài liệu"; quy tắc này đã
được **D-30** thay bằng mục 6 ở trên.
