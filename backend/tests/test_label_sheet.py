"""B8: export of the single-annotator labelling sheet (export_label_sheet.py).

The script never assigns a difficulty label; these tests check the ids, the
page limit, the split, the shuffle and the recheck sample. PDFs are generated
with PyMuPDF in tmp_path, never read from data/raw.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import fitz
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import eval_f1  # noqa: E402
import export_label_sheet as sheet  # noqa: E402

SOURCES_MD = """# Nguồn dữ liệu

| # | File | Tiêu đề | Trang | Cột | Tập |
|---|---|---|---|---|---|
| doc01 | `doc01_x.pdf` | A | 3 | 1 | train |
| doc02 | `doc02_y.pdf` | B | 3 | 1 | **test** |

## Chi tiết
- Chia tập (tạm): **train**
"""

TOPICS = ["river", "forest", "harbour", "market", "garden", "bridge"]


def _prose(page: int, topic: str) -> str:
    return (
        f"On page {page} the {topic} study describes how the local team measured every "
        f"change in the {topic} over several long seasons of careful field work. "
        f"The results for the {topic} were compared with older records kept by the town."
    )


def _write_pdf(path: Path, pages: int, doc_index: int) -> None:
    doc = fitz.open()
    for page_no in range(1, pages + 1):
        page = doc.new_page()
        first = TOPICS[(doc_index + page_no) % len(TOPICS)]
        second = TOPICS[(doc_index + page_no + 3) % len(TOPICS)]
        page.insert_textbox(fitz.Rect(72, 72, 540, 260), _prose(page_no, first), fontsize=11)
        page.insert_textbox(fitz.Rect(72, 300, 540, 330), "Table 1: values", fontsize=11)
        page.insert_textbox(fitz.Rect(72, 360, 540, 560), _prose(page_no, second), fontsize=11)
    doc.save(path)
    doc.close()


@pytest.fixture()
def corpus(tmp_path: Path) -> tuple[Path, Path]:
    raw = tmp_path / "raw"
    raw.mkdir()
    _write_pdf(raw / "doc01_x.pdf", pages=3, doc_index=0)
    _write_pdf(raw / "doc02_y.pdf", pages=3, doc_index=1)
    sources = tmp_path / "sources.md"
    sources.write_text(SOURCES_MD, encoding="utf-8")
    return raw, sources


def _read_sheet(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def test_read_splits_uses_the_tap_column(tmp_path: Path) -> None:
    path = tmp_path / "sources.md"
    path.write_text(SOURCES_MD, encoding="utf-8")
    assert sheet.read_splits(path) == {"doc01": "train", "doc02": "test"}


def test_read_splits_rejects_unknown_split(tmp_path: Path) -> None:
    path = tmp_path / "sources.md"
    path.write_text(SOURCES_MD.replace("| train |", "| dev |"), encoding="utf-8")
    with pytest.raises(ValueError, match="train/test"):
        sheet.read_splits(path)


def test_export_writes_eval_jsonl_and_blank_sheets(corpus, tmp_path: Path) -> None:
    raw, sources = corpus
    out = tmp_path / "labels"
    assert sheet.main(["--raw", str(raw), "--sources", str(sources), "--out", str(out)]) == 0

    rows = [
        json.loads(line) for line in (out / "paragraphs_eval.jsonl").read_text("utf-8").splitlines()
    ]
    assert rows, "no paragraph exported"
    assert set(rows[0]) == {
        "id", "doc", "ordinal", "page_no", "split", "is_prose", "text", "text_sha1"
    }  # fmt: skip
    for row in rows:
        assert row["id"] == f"{row['doc']}:p{row['ordinal']:03d}"
        assert row["text_sha1"] == sheet.text_sha1(row["text"])
        assert row["split"] == {"doc01": "train", "doc02": "test"}[row["doc"]]
    assert any(not row["is_prose"] for row in rows), "the table caption should be non-prose"

    labels = _read_sheet(out / "labels_TV2.csv")
    assert list(labels[0]) == sheet.SHEET_COLUMNS
    prose = {row["id"]: row for row in rows if row["is_prose"]}
    assert {r["paragraph_id"] for r in labels} == set(prose)
    for row in labels:
        assert row["label"] == "" and row["notes"] == ""  # never pre-filled
        assert row["annotator"] == "TV2"
        assert row["split"] == prose[row["paragraph_id"]]["split"]
        assert row["text"] == prose[row["paragraph_id"]]["text"]
    # Excel needs the BOM to read UTF-8
    assert (out / "labels_TV2.csv").read_bytes().startswith(b"\xef\xbb\xbf")

    recheck = _read_sheet(out / "recheck_TV2.csv")
    assert {r["paragraph_id"] for r in recheck} <= {r["paragraph_id"] for r in labels}
    assert {r["paragraph_id"].split(":")[0] for r in recheck} == {"doc01", "doc02"}
    assert all(r["label"] == "" for r in recheck)


def test_page_limit_drops_pages_without_renumbering(corpus, tmp_path: Path) -> None:
    raw, sources = corpus
    full, short = tmp_path / "full", tmp_path / "short"
    common = ["--raw", str(raw), "--sources", str(sources)]
    sheet.main([*common, "--out", str(full), "--max-pages", "3"])
    sheet.main([*common, "--out", str(short), "--max-pages", "1"])

    def load(out: Path) -> dict[str, dict]:
        lines = (out / "paragraphs_eval.jsonl").read_text("utf-8").splitlines()
        return {row["id"]: row for row in map(json.loads, lines)}

    all_rows, first_page = load(full), load(short)
    assert {row["page_no"] for row in first_page.values()} == {1}
    assert len(first_page) < len(all_rows)
    for pid, row in first_page.items():  # same id -> same paragraph
        assert all_rows[pid]["text_sha1"] == row["text_sha1"]


def test_sheet_order_is_shuffled_and_reproducible(corpus, tmp_path: Path) -> None:
    raw, sources = corpus
    common = ["--raw", str(raw), "--sources", str(sources)]
    sheet.main([*common, "--out", str(tmp_path / "a")])
    sheet.main([*common, "--out", str(tmp_path / "b")])
    a = [r["paragraph_id"] for r in _read_sheet(tmp_path / "a" / "labels_TV2.csv")]
    b = [r["paragraph_id"] for r in _read_sheet(tmp_path / "b" / "labels_TV2.csv")]
    assert a == b
    assert a != sorted(a)


def test_recheck_is_stratified_per_document() -> None:
    rows = [
        sheet.EvalParagraph(f"doc0{d}:p{i:03d}", f"doc0{d}", i, 1, "train", True, "t", "h")
        for d, n in ((1, 50), (2, 30), (3, 4))
        for i in range(n)
    ]
    picked = sheet.recheck_sample(rows, share=0.1, seed=7)
    per_doc = {d: sum(r.doc == d for r in picked) for d in ("doc01", "doc02", "doc03")}
    assert per_doc == {"doc01": 5, "doc02": 3, "doc03": 1}  # at least one per document
    assert picked == sheet.recheck_sample(rows, share=0.1, seed=7)


def test_refuses_to_overwrite_a_sheet_with_labels(corpus, tmp_path: Path) -> None:
    raw, sources = corpus
    out = tmp_path / "labels"
    args = ["--raw", str(raw), "--sources", str(sources), "--out", str(out)]
    sheet.main(args)
    path = out / "labels_TV2.csv"
    rows = _read_sheet(path)
    rows[0]["label"] = "2"
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=sheet.SHEET_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)

    with pytest.raises(FileExistsError):
        sheet.main(args)
    assert _read_sheet(path)[0]["label"] == "2"  # labels kept
    sheet.main([*args, "--overwrite"])
    assert _read_sheet(path)[0]["label"] == ""


def test_eval_f1_reads_the_bom_sheet(corpus, tmp_path: Path) -> None:
    """labels_TV2.csv is written with a BOM for Excel; eval_f1 must still see the ids."""
    raw, sources = corpus
    out = tmp_path / "labels"
    sheet.main(["--raw", str(raw), "--sources", str(sources), "--out", str(out)])
    path = out / "labels_TV2.csv"
    rows = _read_sheet(path)
    for row in rows:
        row["label"] = "1"  # placeholder value for the parser test, not a difficulty label
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=sheet.SHEET_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)

    loaded = eval_f1.load_rows(path)
    assert {r["paragraph_id"] for r in loaded} == {r["paragraph_id"] for r in rows}


def test_export_voa_txt_to_separate_sheet(tmp_path: Path) -> None:
    raw_easy = tmp_path / "raw_easy"
    raw_easy.mkdir()
    (raw_easy / "voa01_sample-one.txt").write_text(
        f"{_prose(1, 'river')}\n\n{_prose(2, 'forest')}\n", encoding="utf-8"
    )
    (raw_easy / "voa05_sample-two.txt").write_text(
        f"{_prose(1, 'bridge')}\n\nTable 1: short\n", encoding="utf-8"
    )
    sources = tmp_path / "sources.md"
    sources.write_text(
        SOURCES_MD
        + "\n## VOA\n| # | File | Tập |\n|---|---|---|\n"
        + "| voa01 | `voa01_sample-one.txt` | train |\n"
        + "| voa05 | `voa05_sample-two.txt` | test |\n",
        encoding="utf-8",
    )
    out_csv = tmp_path / "labels" / "labels_voa_draft.csv"
    assert (
        sheet.main(
            [
                "--raw",
                str(raw_easy),
                "--sources",
                str(sources),
                "--sheet-out",
                str(out_csv),
            ]
        )
        == 0
    )
    assert out_csv.exists()
    assert not (tmp_path / "labels" / "labels_TV2.csv").exists()
    rows = _read_sheet(out_csv)
    assert list(rows[0]) == sheet.SHEET_COLUMNS
    by_id = {r["paragraph_id"]: r for r in rows}
    assert set(by_id) == {"voa01:p000", "voa01:p001", "voa05:p000"}
    assert by_id["voa01:p000"]["split"] == "train"
    assert by_id["voa01:p001"]["split"] == "train"
    assert by_id["voa05:p000"]["split"] == "test"
    assert all(r["label"] == "" and r["notes"] == "" for r in rows)
