"""Merge positional LLM labels (data/labels/_llm/bNN.txt) with paragraph ids from
labels_final.csv (same order) into data/labels/labels_llm.csv, then report label
distribution and agreement with the existing rubric labels.

The positional mapping avoids hand-typing paragraph ids (which had transcription
errors). Each bNN.txt has one label per line, in the exact order the paragraph ids
appear in labels_final.csv.
"""

from __future__ import annotations

import csv
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
LABELS = ROOT / "data" / "labels"
LLM = LABELS / "_llm"
VALID = {"easy", "medium", "hard"}


def main() -> int:
    base_rows = list(csv.DictReader((LABELS / "labels_final.csv").open(encoding="utf-8")))
    ordered_ids = [r["paragraph_id"] for r in base_rows]

    llm_labels: list[str] = []
    for path in sorted(LLM.glob("b*.txt")):
        for line in path.read_text(encoding="utf-8").splitlines():
            label = line.strip().lower()
            if label:
                if label not in VALID:
                    raise SystemExit(f"invalid label {label!r} in {path.name}")
                llm_labels.append(label)

    if len(llm_labels) != len(ordered_ids):
        raise SystemExit(f"count mismatch: {len(llm_labels)} labels vs {len(ordered_ids)} ids")

    base_by_id = {r["paragraph_id"]: r for r in base_rows if r.get("paragraph_id")}
    agree = 0
    rows = []
    for pid, label in zip(ordered_ids, llm_labels, strict=False):
        base = base_by_id[pid]
        if base["label"] == label:
            agree += 1
        rows.append(
            {
                "paragraph_id": pid,
                "label": label,
                "annotator": "llm_single",
                "split": base["split"],
                "notes": base["notes"],
                "text": base["text"],
            }
        )

    out = LABELS / "labels_llm.csv"
    with out.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(
            fh, fieldnames=["paragraph_id", "label", "annotator", "split", "notes", "text"]
        )
        writer.writeheader()
        writer.writerows(rows)

    dist = Counter(r["label"] for r in rows)
    print(f"[merge] wrote {len(rows)} rows -> {out}")
    print(f"[merge] distribution: {dict(dist)}")
    print(f"[merge] agreement with rubric labels: {agree}/{len(rows)} = {agree / len(rows):.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
