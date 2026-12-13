"""Diagnose domain transfer: how does the OneStopEnglish-trained deberta+lr model label
our real academic PDF paragraphs vs the pooled distribution?

Run: HF_HOME=D:/hf-cache python scripts/diagnose_transfer.py
"""

from __future__ import annotations

import csv
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services import difficulty_model  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent.parent


def main() -> int:
    rows = list(csv.DictReader((ROOT / "data/labels/labels_llm.csv").open(encoding="utf-8")))
    preds: Counter = Counter()
    true_llm: Counter = Counter()
    for r in rows:
        res = difficulty_model.score_paragraph(r["text"])
        lvl = res.get("intrinsic_level")
        if lvl:
            preds[lvl] += 1
        true_llm[r["label"]] += 1
    print("deberta+lr predictions on 600 real PDF paragraphs:", dict(preds))
    print("LLM true labels:                                ", dict(true_llm))
    # per-source breakdown
    src_pred: dict[str, Counter] = {}
    for r in rows:
        src = r["paragraph_id"].split("_")[0]
        res = difficulty_model.score_paragraph(r["text"])
        lvl = res.get("intrinsic_level") or "none"
        src_pred.setdefault(src, Counter())[lvl] += 1
    for src, c in src_pred.items():
        print(f"  {src:6s}: {dict(c)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
