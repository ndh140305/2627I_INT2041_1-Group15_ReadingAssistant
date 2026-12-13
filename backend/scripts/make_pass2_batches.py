"""Build PASS-2 labeling batches: same 600 paragraphs, shuffled (seed fixed),
written as '### id\ntext' blocks of 75 for positional labeling.

Run: python scripts/make_pass2_batches.py
"""

from __future__ import annotations

import csv
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
SRC = ROOT / "data/labels/labels_llm.csv"
OUT = ROOT / "data/labels/_llm"
BATCH = 75


def main() -> int:
    rows = list(csv.DictReader(SRC.open(encoding="utf-8")))
    ids = [r["paragraph_id"] for r in rows]
    texts = [r["text"] for r in rows]
    order = list(range(len(rows)))
    random.Random(20261127).shuffle(order)

    OUT.mkdir(parents=True, exist_ok=True)
    for i in range(0, len(order), BATCH):
        chunk = order[i : i + BATCH]
        b = i // BATCH
        path = OUT / f"p2_batch_{b:02d}.txt"
        with path.open("w", encoding="utf-8") as fh:
            for idx in chunk:
                fh.write(f"### {ids[idx]}\n{texts[idx]}\n")
        print(f"wrote {path.name}: {len(chunk)} paragraphs")
    print(f"total={len(order)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
