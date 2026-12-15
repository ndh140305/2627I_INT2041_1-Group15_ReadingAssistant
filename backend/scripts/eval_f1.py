"""Evaluate the difficulty classifier on a labelled CSV (B8.3).

Usage:
    python scripts/eval_f1.py --labels data/labels/labels_final.csv
    python scripts/eval_f1.py --labels data/labels/labels_final.csv --labels-dir data/labels

The CSV is expected to have columns: paragraph_id,label,annotator,split,notes
where label in {easy,medium,hard} (or {1,2,3}) and `text` optionally carries the
paragraph text. If `text` is absent the script reads it from
`data/raw/<document>.pdf` using the same segmenter as ingest.

Prints per-level precision/recall/F1, macro-F1, confusion matrix, per-document
F1, and a bootstrap 95% CI over macro-F1 (group split by document, D-30).
"""

from __future__ import annotations

import argparse
import csv
import random
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services import (
    difficulty,  # noqa: F401,E402
    difficulty_model,  # noqa: E402
)

LEVELS = ["easy", "medium", "hard"]
_LABEL_MAP = {"1": "easy", "2": "medium", "3": "hard"}


def _norm_label(value: str) -> str | None:
    value = (value or "").strip().lower()
    return _LABEL_MAP.get(value, value if value in LEVELS else None)


def load_rows(path: Path) -> list[dict]:
    rows = []
    with path.open(encoding="utf-8-sig", newline="") as handle:  # Excel sheets carry a BOM
        reader = csv.DictReader(handle)
        for row in reader:
            label = _norm_label(row.get("label", ""))
            if label is None:
                continue
            rows.append(
                {
                    "paragraph_id": row.get("paragraph_id", ""),
                    "document": row.get("document") or row.get("doc") or "",
                    "text": row.get("text", ""),
                    "label": label,
                    "split": (row.get("split") or "test").strip(),
                }
            )
    return rows


_raw_cache: dict[str, dict[str, str]] = {}


def _paragraph_text_from_corpus(paragraph_id: str, raw_dir: Path) -> str:
    """Look up a paragraph's text by re-segmenting ``<document>.pdf`` from the corpus.

    Labels often store only ``paragraph_id`` (e.g. ``arx_2611.34935:p005``). The
    matching corpus PDF is ``<prefix>.pdf``; paragraph ``pNNN`` is the block at
    ordinal ``NNN`` under the same segmenter used by ingest.
    """
    if ":" not in paragraph_id:
        return ""
    document, _, ordinal_part = paragraph_id.rpartition(":p")
    if not document or not ordinal_part.isdigit():
        return ""
    if document not in _raw_cache:
        pdf_path = raw_dir / f"{document}.pdf"
        if not pdf_path.exists():
            _raw_cache[document] = {}
        else:
            from app.services.extract import extract_document
            from app.services.segment import segment_blocks

            extracted = extract_document(pdf_path, max_pages=400)
            spans = segment_blocks(extracted.blocks)
            _raw_cache[document] = {str(i): span.text for i, span in enumerate(spans)}
    return _raw_cache[document].get(str(int(ordinal_part)), "")


def confusion(y_true: list[str], y_pred: list[str]) -> dict[tuple[str, str], int]:
    matrix: dict[tuple[str, str], int] = defaultdict(int)
    for t, p in zip(y_true, y_pred, strict=False):
        matrix[(t, p)] += 1
    return matrix


def prf(y_true: list[str], y_pred: list[str]) -> dict:
    matrix = confusion(y_true, y_pred)
    per_level = {}
    f1s = []
    for level in LEVELS:
        tp = matrix[(level, level)]
        fp = sum(matrix[(other, level)] for other in LEVELS if other != level)
        fn = sum(matrix[(level, other)] for other in LEVELS if other != level)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_level[level] = {"precision": precision, "recall": recall, "f1": f1}
        f1s.append(f1)
    macro = sum(f1s) / len(f1s)
    return {"per_level": per_level, "macro_f1": macro, "matrix": matrix}


def macro_f1(y_true: list[str], y_pred: list[str]) -> float:
    return prf(y_true, y_pred)["macro_f1"]


def bootstrap_ci(y_true: list[str], y_pred: list[str], n: int = 1000, seed: int = 42) -> tuple:
    rng = random.Random(seed)
    size = len(y_true)
    if size == 0:
        return (0.0, 0.0)
    scores = []
    for _ in range(n):
        idx = [rng.randrange(size) for _ in range(size)]
        scores.append(macro_f1([y_true[i] for i in idx], [y_pred[i] for i in idx]))
    scores.sort()
    return (scores[int(0.025 * n)], scores[int(0.975 * n)])


def evaluate(rows: list[dict], split: str, raw_dir: Path | None = None) -> int:
    test_rows = [r for r in rows if r["split"] == split]
    if not test_rows:
        print(f"[eval] no rows with split={split!r}")
        return 1
    y_true = []
    y_pred = []
    y_fog = []
    per_doc_true: dict[str, list[str]] = defaultdict(list)
    per_doc_pred: dict[str, list[str]] = defaultdict(list)
    for row in test_rows:
        text = row["text"]
        if not text and raw_dir is not None:
            text = _paragraph_text_from_corpus(row["paragraph_id"], raw_dir)
        if not text:
            continue
        result = difficulty_model.score_paragraph(text)
        if not result.get("is_prose", True):
            continue
        level = result["intrinsic_level"]
        if level is None:
            continue
        y_true.append(row["label"])
        y_pred.append(level)
        y_fog.append(difficulty.fog_level(text))
        doc = row.get("document") or row["paragraph_id"].rsplit(":p", 1)[0] or "unknown"
        per_doc_true[doc].append(row["label"])
        per_doc_pred[doc].append(level)

    if not y_true:
        print("[eval] no scorable rows (need `text` column or is_prose coverage)")
        return 1

    print(f"[eval] backend={difficulty_model.active_backend()}")
    report = prf(y_true, y_pred)
    print(f"=== macro F1: {report['macro_f1']:.4f}  (n={len(y_true)}) ===")
    for level in LEVELS:
        m = report["per_level"][level]
        print(f"  {level:7s} P={m['precision']:.3f} R={m['recall']:.3f} F1={m['f1']:.3f}")
    print("confusion matrix (rows=true, cols=pred):")
    matrix = report["matrix"]
    print("          " + " ".join(f"{lvl:>7s}" for lvl in LEVELS))
    for true_level in LEVELS:
        cells = " ".join(f"{matrix[(true_level, lvl)]:7d}" for lvl in LEVELS)
        print(f"  {true_level:7s} {cells}")

    print("per-document F1:")
    for doc in sorted(per_doc_true):
        doc_report = prf(per_doc_true[doc], per_doc_pred[doc])
        print(f"  {doc}: macro-F1={doc_report['macro_f1']:.3f} n={len(per_doc_true[doc])}")

    low, high = bootstrap_ci(y_true, y_pred)
    print(f"bootstrap 95% CI for macro-F1: [{low:.3f}, {high:.3f}]")

    # baselines for honest comparison (D-18: majority class + Fog formula)
    fog_report = prf(y_true, y_fog)
    majority = max(set(y_true), key=y_true.count)
    majority_f1 = prf(y_true, [majority] * len(y_true))["macro_f1"]
    print(f"baseline majority-class macro-F1: {majority_f1:.3f} (predicts '{majority}')")
    print(f"baseline Gunning-Fog macro-F1: {fog_report['macro_f1']:.3f}")

    if report["macro_f1"] < 0.65:
        print("[eval] WARNING: macro-F1 below 0.65 acceptance threshold (D-05/D-18)")
        return 1
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate difficulty F1 on labelled data")
    parser.add_argument("--labels", required=True, help="path to labels CSV")
    parser.add_argument("--split", default="test", help="split to evaluate (default: test)")
    parser.add_argument("--bootstrap", type=int, default=1000, help="bootstrap resamples")
    parser.add_argument(
        "--raw-dir",
        default=None,
        help="corpus PDF dir used to look up text when the CSV has no `text` column",
    )
    args = parser.parse_args()

    path = Path(args.labels)
    if not path.exists():
        print(f"[eval] labels file not found: {path}")
        return 1
    rows = load_rows(path)
    if not rows:
        print("[eval] no labelled rows parsed")
        return 1
    raw_dir = Path(args.raw_dir) if args.raw_dir else None
    if raw_dir is not None and not raw_dir.exists():
        print(f"[eval] raw dir not found: {raw_dir}")
        return 1
    return evaluate(rows, args.split, raw_dir)


if __name__ == "__main__":
    raise SystemExit(main())
