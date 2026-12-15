"""Proper zero-shot test of agentlans/deberta-v3-base-readability-v2 as a REGRESSION
model (predicted grade level), mapped to 3 levels, on OneStopEnglish human labels.
No training. This is the D-23 "off-the-shelf model" comparison.

Run: HF_HOME=D:/hf-cache python scripts/zeroshot_regression.py
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent.parent
DATA = ROOT / "data" / "external" / "onestop.jsonl"
MODELS = [
    "agentlans/deberta-v3-base-readability-v2",
    "agentlans/deberta-v3-xsmall-readability-v2",
]


def macro_f1(y_true, y_pred) -> float:
    f1s = []
    for k in range(3):
        tp = sum(1 for t, p in zip(y_true, y_pred, strict=False) if t == k and p == k)
        fp = sum(1 for t, p in zip(y_true, y_pred, strict=False) if t != k and p == k)
        fn = sum(1 for t, p in zip(y_true, y_pred, strict=False) if t == k and p != k)
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        f1s.append(2 * prec * rec / (prec + rec) if prec + rec else 0.0)
    return sum(f1s) / 3


def main() -> int:
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    torch.set_num_threads(6)
    rows = [json.loads(line) for line in DATA.open(encoding="utf-8")]
    texts = [r["text"] for r in rows]
    y = np.array([r["label"] for r in rows])

    for mid in MODELS:
        try:
            tok = AutoTokenizer.from_pretrained(mid)
            model = AutoModelForSequenceClassification.from_pretrained(mid)
            model.eval()
            scores = []
            for s in range(0, len(texts), 16):
                batch = texts[s : s + 16]
                inp = tok(batch, return_tensors="pt", truncation=True, max_length=512, padding=True)
                with torch.no_grad():
                    logits = model(**inp).logits.squeeze(-1)
                scores.extend(logits.cpu().numpy().tolist())
            scores = np.array(scores)
            rng = f"{scores.min():.2f}-{scores.max():.2f} med={np.median(scores):.2f}"
            print(f"[{mid}] grade range: {rng}")
            # try threshold sets by percentiles of predicted grade -> 3 levels
            for name, th in [
                ("grade<8 / <13", (8, 13)),
                ("grade<10 / <14", (10, 14)),
                ("percentile 33/66", tuple(np.percentile(scores, [33, 66]))),
            ]:
                lo, hi = th
                pred = [0 if v < lo else 1 if v < hi else 2 for v in scores]
                print(f"   map {name}: macro-F1={macro_f1(y, pred):.3f}")
            # correlation with human label
            print(f"   Pearson r(score, human_label)={np.corrcoef(scores, y)[0,1]:.3f}")
        except Exception as exc:  # noqa: BLE001
            print(f"[{mid}] FAIL: {str(exc)[:140]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
