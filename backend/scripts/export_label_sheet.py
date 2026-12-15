"""Export the paragraphs of the eval PDFs for single-annotator labelling (B8).

Does NOT assign any difficulty label. It runs the ingest extractor + segmenter on
every PDF in ``data/raw`` and writes, in ``--out`` (default ``data/labels``):

* ``paragraphs_eval.jsonl``  one JSON object per paragraph (pages <= --max-pages):
  ``id`` ("docNN:pNNN"), ``doc``, ``ordinal``, ``page_no``, ``split``, ``is_prose``,
  ``text``, ``text_sha1``. ``text_sha1`` lets a later run detect that the
  extractor changed a paragraph after it was labelled.
* ``labels_TV2.csv``  the sheet to fill in: ``paragraph_id,label,annotator,split,
  notes,text``; ``label`` empty, ``annotator`` = TV2, prose paragraphs only, rows
  shuffled with a fixed seed so the previous row never hints at the next one.
* ``recheck_TV2.csv``  same columns, ~10% of the sheet drawn per document
  (stratified, fixed seed), for relabelling a few days later without looking at
  the first labels (intra-annotator consistency).

Ids are the ingest/eval_f1 ordinals: the whole PDF is extracted (document-level
steps such as header/footer removal and column detection depend on every page)
and only then are paragraphs beyond ``--max-pages`` dropped, so a smaller limit
never renumbers a paragraph. The split comes from the "Tập" column of
``data/sources.md``.

CSV files are UTF-8 with BOM so Excel opens Vietnamese notes correctly.

Usage (from backend/):
    python scripts/export_label_sheet.py --max-pages 8
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import random
import re
import sys
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

ROOT = Path(__file__).resolve().parents[2]
ANNOTATOR = "TV2"
SHEET_COLUMNS = ["paragraph_id", "label", "annotator", "split", "notes", "text"]
_DOC_ID = re.compile(r"^((?:doc|voa)\d{2})", re.IGNORECASE)
_BLANK_LINES = re.compile(r"\n\s*\n")
_SPLITS = {"train", "test"}


@dataclass
class EvalParagraph:
    id: str
    doc: str
    ordinal: int
    page_no: int
    split: str
    is_prose: bool
    text: str
    text_sha1: str


def doc_id_from_stem(stem: str) -> str:
    """``doc03_arxiv_2611.05374`` -> ``doc03``; ``voa12_nasa-...`` -> ``voa12``."""
    match = _DOC_ID.match(stem)
    if not match:
        raise ValueError(f"file name must start with docNN or voaNN: {stem}")
    return match.group(1).lower()


def paragraph_id(doc: str, ordinal: int) -> str:
    return f"{doc}:p{ordinal:03d}"


def text_sha1(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


def read_splits(sources_md: Path) -> dict[str, str]:
    """``{"doc01": "train", ...}`` from the summary table of data/sources.md.

    The column is found by its header ("Tập"), not by position, so adding a
    column to the table does not silently shift the split.
    """
    splits: dict[str, str] = {}
    column: int | None = None
    for line in sources_md.read_text(encoding="utf-8").splitlines():
        if not line.startswith("|"):
            column = None
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if column is None:
            if "Tập" in cells:
                column = cells.index("Tập")
            continue
        match = _DOC_ID.match(cells[0])
        if match and column < len(cells):
            value = cells[column].strip("* ").lower()
            if value not in _SPLITS:
                raise ValueError(f"{cells[0]}: split must be train/test, got {cells[column]!r}")
            splits[match.group(1).lower()] = value
    if not splits:
        raise ValueError(f"no docNN rows with a 'Tập' column in {sources_md}")
    return splits


def paragraphs_from_pdf(path: Path, split: str, max_pages: int) -> list[EvalParagraph]:
    from app.services.difficulty import is_prose
    from app.services.extract import extract_document
    from app.services.segment import segment_blocks

    doc = doc_id_from_stem(path.stem)
    spans = segment_blocks(extract_document(path, max_pages=400).blocks)
    rows = []
    for ordinal, span in enumerate(spans):
        if span.page_no > max_pages:
            continue
        rows.append(
            EvalParagraph(
                id=paragraph_id(doc, ordinal),
                doc=doc,
                ordinal=ordinal,
                page_no=span.page_no,
                split=split,
                is_prose=is_prose(span.text),
                text=span.text,
                text_sha1=text_sha1(span.text),
            )
        )
    return rows


def paragraphs_from_text(path: Path, split: str) -> list[EvalParagraph]:
    """Read a reflowed plain-text source (e.g. VOA ``*.txt``) separated by blank lines."""
    from app.services.difficulty import is_prose

    doc = doc_id_from_stem(path.stem)
    raw = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    blocks = [" ".join(block.split()) for block in _BLANK_LINES.split(raw)]
    rows = []
    for ordinal, text in enumerate(block for block in blocks if block):
        rows.append(
            EvalParagraph(
                id=paragraph_id(doc, ordinal),
                doc=doc,
                ordinal=ordinal,
                page_no=1,
                split=split,
                is_prose=is_prose(text),
                text=text,
                text_sha1=text_sha1(text),
            )
        )
    return rows


def load_corpus(raw_dir: Path, splits: dict[str, str], max_pages: int) -> list[EvalParagraph]:
    files = sorted(
        path
        for path in raw_dir.iterdir()
        if path.is_file() and path.suffix.lower() in {".pdf", ".txt"}
    )
    if not files:
        raise FileNotFoundError(f"no PDF or TXT in {raw_dir}")
    rows: list[EvalParagraph] = []
    for path in files:
        doc = doc_id_from_stem(path.stem)
        if doc not in splits:
            raise ValueError(f"{path.name}: {doc} has no split in data/sources.md")
        if path.suffix.lower() == ".pdf":
            rows.extend(paragraphs_from_pdf(path, splits[doc], max_pages))
        else:
            rows.extend(paragraphs_from_text(path, splits[doc]))
    return rows


def shuffled_sheet(rows: list[EvalParagraph], *, seed: int) -> list[EvalParagraph]:
    """Prose paragraphs only, in a fixed random order."""
    sheet = [row for row in rows if row.is_prose]
    random.Random(seed).shuffle(sheet)
    return sheet


def recheck_sample(sheet: list[EvalParagraph], *, share: float, seed: int) -> list[EvalParagraph]:
    """``share`` of the sheet, drawn per document (at least one per document).

    Drawn from the sheet itself so every recheck row also has a first label to
    compare with; shuffled again so the second pass does not follow the order of
    the first.
    """
    rng = random.Random(seed)
    by_doc: dict[str, list[EvalParagraph]] = defaultdict(list)
    for row in sheet:
        by_doc[row.doc].append(row)
    picked: list[EvalParagraph] = []
    for doc in sorted(by_doc):
        pool = sorted(by_doc[doc], key=lambda r: r.ordinal)
        n = min(len(pool), max(1, round(share * len(pool))))
        picked.extend(rng.sample(pool, n))
    rng.shuffle(picked)
    return picked


def write_jsonl(rows: list[EvalParagraph], path: Path) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(asdict(row), ensure_ascii=False) + "\n")


def write_sheet(rows: list[EvalParagraph], path: Path, *, overwrite: bool) -> None:
    if path.exists() and not overwrite and _has_labels(path):
        raise FileExistsError(f"{path} already has labels; pass --overwrite to replace it")
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(SHEET_COLUMNS)
        for row in rows:
            writer.writerow([row.id, "", ANNOTATOR, row.split, "", row.text])


def _has_labels(path: Path) -> bool:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return any((row.get("label") or "").strip() for row in csv.DictReader(handle))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--raw", type=Path, default=ROOT / "data" / "raw")
    parser.add_argument("--sources", type=Path, default=ROOT / "data" / "sources.md")
    parser.add_argument("--out", type=Path, default=ROOT / "data" / "labels")
    parser.add_argument(
        "--sheet-out",
        type=Path,
        default=None,
        help="write only a single shuffled CSV sheet to this path (leaves other sheets untouched)",
    )
    parser.add_argument("--max-pages", type=int, default=8, help="keep pages 1..N of each PDF")
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--recheck-share", type=float, default=0.10)
    parser.add_argument(
        "--overwrite", action="store_true", help="replace sheets that already hold labels"
    )
    args = parser.parse_args(argv)
    if args.max_pages < 1:
        parser.error("--max-pages must be >= 1")
    if not 0 < args.recheck_share <= 1:
        parser.error("--recheck-share must be in (0, 1]")

    rows = load_corpus(args.raw, read_splits(args.sources), args.max_pages)
    sheet = shuffled_sheet(rows, seed=args.seed)

    if args.sheet_out is not None:
        args.sheet_out.parent.mkdir(parents=True, exist_ok=True)
        write_sheet(sheet, args.sheet_out, overwrite=args.overwrite)
        train_n = sum(1 for r in sheet if r.split == "train")
        test_n = sum(1 for r in sheet if r.split == "test")
        print(
            f"[export] wrote {len(sheet)} prose paragraphs ({train_n} train, {test_n} test) "
            f"out of {len(rows)} total -> {args.sheet_out}"
        )
        return 0

    recheck = recheck_sample(sheet, share=args.recheck_share, seed=args.seed + 1)

    args.out.mkdir(parents=True, exist_ok=True)
    write_jsonl(rows, args.out / "paragraphs_eval.jsonl")
    write_sheet(sheet, args.out / f"labels_{ANNOTATOR}.csv", overwrite=args.overwrite)
    write_sheet(recheck, args.out / f"recheck_{ANNOTATOR}.csv", overwrite=args.overwrite)

    per_doc: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0])
    for row in rows:
        per_doc[row.doc][0] += 1
        per_doc[row.doc][1] += row.is_prose
    for row in recheck:
        per_doc[row.doc][2] += 1
    print(f"[export] pages <= {args.max_pages}, seed {args.seed}")
    print("doc     split  paragraphs  prose  recheck")
    for doc in sorted(per_doc):
        total, prose, again = per_doc[doc]
        split = next(r.split for r in rows if r.doc == doc)
        print(f"{doc}   {split:<5}  {total:>10}  {prose:>5}  {again:>7}")
    print(
        f"total: {len(rows)} paragraphs, {len(sheet)} to label, {len(recheck)} to relabel "
        f"({math.floor(100 * len(recheck) / max(1, len(sheet)))}%)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
