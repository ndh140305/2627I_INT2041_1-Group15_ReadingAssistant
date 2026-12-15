"""Extract paragraph id + text from labels_final.csv into a compact, batched plain-text
file for manual (LLM) labelling. Produces data/labels/_to_label/batch_NN.txt.
"""

from __future__ import annotations

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
SRC = ROOT / "data" / "labels" / "labels_final.csv"
OUT = ROOT / "data" / "labels" / "_to_label"

BATCH = 75


def main() -> int:
    rows = list(csv.DictReader(SRC.open(encoding="utf-8")))
    OUT.mkdir(parents=True, exist_ok=True)
    # keep original order for reproducibility
    for b in range((len(rows) + BATCH - 1) // BATCH):
        chunk = rows[b * BATCH : (b + 1) * BATCH]
        lines = []
        for r in chunk:
            text = " ".join(r["text"].split())
            lines.append(f"### {r['paragraph_id']}\n{text}\n")
        (OUT / f"batch_{b:02d}.txt").write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {len(rows)} rows into {(len(rows)+BATCH-1)//BATCH} batches -> {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
