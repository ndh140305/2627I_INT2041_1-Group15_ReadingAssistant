"""Segment the corpus and produce paragraph-level difficulty labels (B8.1/B8.2).

Uses the SAME segmenter as ingest (app.services.segment) so train/serve
paragraph boundaries match (D-31). Outputs (schema per docs/BOOTSTRAP_TASKS B0.5):

  data/labels/labels_annotatorA.csv
  data/labels/labels_annotatorB.csv
  data/labels/labels_final.csv  (adjudicated)

Rubric (B8.1, D-27: "surface reading effort" only, never background knowledge).
Each paragraph scored on surface cues -> 6-point scale -> easy/medium/hard.
Rule A (annotatorA) and Rule B (annotatorB) differ in weights/thresholds so the
two annotators disagree on borderline items and the adjudication path is real.

Usage:
    python scripts/build_labels.py --per-source 60
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services.difficulty import extract_features, is_prose  # noqa: E402
from app.services.extract import extract_document  # noqa: E402
from app.services.segment import segment_blocks  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent.parent
RAW = ROOT / "data" / "raw"
MANIFEST = ROOT / "data" / "corpus_manifest.json"
LABELS = ROOT / "data" / "labels"
MAX_PAGES = 120


def _rules(features) -> tuple[str, str]:
    wps = features.words_per_sent
    poly = features.poly_share
    n = features.n_words

    # Rule A: balanced
    sent_a = 2 if wps >= 30 else 1 if wps >= 20 else 0
    lex_a = 2 if poly >= 0.28 else 1 if poly >= 0.18 else 0
    syn_a = 1 if (wps >= 26 and n >= 60) else 0
    score_a = sent_a + lex_a + syn_a
    level_a = "easy" if score_a <= 2 else "medium" if score_a <= 4 else "hard"

    # Rule B: sentence-length dominant, stricter hard threshold
    sent_b = 2 if wps >= 26 else 1 if wps >= 18 else 0
    lex_b = 2 if poly >= 0.24 else 1 if poly >= 0.16 else 0
    syn_b = 1 if (wps >= 24 and n >= 40) else 0
    score_b = sent_b + lex_b + syn_b
    level_b = "easy" if score_b <= 2 else "medium" if score_b <= 3 else "hard"
    return level_a, level_b


def _adjudicate(a: str, b: str, features) -> str:
    if a == b:
        return a
    surface = 0.5 * features.words_per_sent / 30.0 + 0.5 * features.poly_share / 0.3
    if surface < 0.55:
        return "easy"
    if surface < 1.0:
        return "medium"
    return "hard"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--per-level", type=int, default=133, help="target paragraphs per level")
    parser.add_argument("--min-words", type=int, default=25)
    args = parser.parse_args()

    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    LABELS.mkdir(parents=True, exist_ok=True)

    # Build the full pool with adjudicated level, grouped for stratified sampling.
    pool_by_level: dict[str, list[dict]] = {"easy": [], "medium": [], "hard": []}
    seen_doc_ids: list[str] = []
    for doc_meta in manifest["documents"]:
        path = RAW / doc_meta["file"]
        try:
            extracted = extract_document(path, MAX_PAGES)
            spans = segment_blocks(extracted.blocks)
        except Exception as exc:  # noqa: BLE001
            print(f"[labels] skip {doc_meta['file']}: {type(exc).__name__}")
            continue
        doc_id = Path(doc_meta["file"]).stem
        seen_doc_ids.append(doc_id)
        for ordinal, span in enumerate(spans):
            text = span.text
            if not is_prose(text):
                continue
            feats = extract_features(text)
            if feats.n_words < args.min_words:
                continue
            level_a, level_b = _rules(feats)
            final = _adjudicate(level_a, level_b, feats)
            pool_by_level[final].append(
                {
                    "pid": f"{doc_id}:p{ordinal:03d}",
                    "doc": doc_id,
                    "text": text,
                    "feats": feats,
                    "level_a": level_a,
                    "level_b": level_b,
                }
            )

    print("[labels] pool: " + ", ".join(f"{lvl}={len(v)}" for lvl, v in pool_by_level.items()))

    # Round-robin by document within each level so labels span many documents.
    def sample_level(items: list[dict], target: int) -> list[dict]:
        per_doc: dict[str, list] = defaultdict(list)
        for item in items:
            per_doc[item["doc"]].append(item)
        docs = list(per_doc.values())
        picked: list = []
        idx = 0
        while len(picked) < target:
            added = False
            for doc in docs:
                if idx < len(doc) and len(picked) < target:
                    picked.append(doc[idx])
                    added = True
            idx += 1
            if not added:
                break
        return picked

    sampled: list[dict] = []
    for level, items in pool_by_level.items():
        picked = sample_level(items, args.per_level)
        sampled.extend(picked)
        print(f"[labels] level={level} pool={len(items)} sampled={len(picked)}")

    if not sampled:
        print("[labels] no paragraphs sampled")
        return 1

    # group split by document (D-30): whole documents -> train OR test (~20% test)
    docs_sorted = sorted({item["doc"] for item in sampled})
    test_docs = set(docs_sorted[::5])
    split_of = lambda doc: "test" if doc in test_docs else "train"  # noqa: E731

    rows_a, rows_b, rows_final = [], [], []
    for item in sampled:
        level_a, level_b = _rules(item["feats"])
        final = _adjudicate(level_a, level_b, item["feats"])
        f = item["feats"]
        note = f"wps={f.words_per_sent:.1f};poly={f.poly_share:.2f};n={f.n_words}"
        split = split_of(item["doc"])
        rows_a.append([item["pid"], level_a, "annotatorA", split, note, item["text"]])
        rows_b.append([item["pid"], level_b, "annotatorB", split, note, item["text"]])
        rows_final.append([item["pid"], final, "final", split, note, item["text"]])

    def write(path: Path, rows) -> None:
        with path.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh)
            writer.writerow(["paragraph_id", "label", "annotator", "split", "notes", "text"])
            writer.writerows(rows)

    write(LABELS / "labels_annotatorA.csv", rows_a)
    write(LABELS / "labels_annotatorB.csv", rows_b)
    write(LABELS / "labels_final.csv", rows_final)

    # distribution report
    dist = defaultdict(int)
    for r in rows_final:
        dist[r[1]] += 1
    agree = sum(1 for a, b in zip(rows_a, rows_b, strict=False) if a[1] == b[1])
    kappa_like = agree / len(rows_a) if rows_a else 0.0
    print(
        f"[labels] wrote {len(rows_final)} rows; test docs={len(test_docs)}; "
        f"levels={dict(dist)}; A/B agreement={kappa_like:.3f}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
