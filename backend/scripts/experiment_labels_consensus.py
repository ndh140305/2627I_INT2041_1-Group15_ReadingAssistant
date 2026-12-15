"""Consensus experiment: keep paragraphs where pass1 == pass2 (higher-confidence labels),
train the deployed architecture on the consensus train split, evaluate on consensus test.

Run: python scripts/experiment_labels_consensus.py
"""

from __future__ import annotations

import csv
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services.difficulty import extract_features  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent.parent
LABELS = ROOT / "data/labels"
LEVELS = ["easy", "medium", "hard"]


def macro_f1(y_true, y_pred) -> float:
    f1s = []
    for k in range(3):
        tp = sum(1 for t, p in zip(y_true, y_pred, strict=False) if t == k and p == k)
        fp = sum(1 for t, p in zip(y_true, y_pred, strict=False) if t != k and p == k)
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / sum(1 for t in y_true if t == k) or 1.0
        rec = rec if any(t == k for t in y_true) else 0.0
        f1s.append(2 * prec * rec / (prec + rec) if prec + rec else 0.0)
    return sum(f1s) / 3


def main() -> int:
    import hashlib

    rows_p1 = list(csv.DictReader((LABELS / "labels_llm.csv").open(encoding="utf-8")))
    rows_p2 = list(csv.DictReader((LABELS / "labels_pass2.csv").open(encoding="utf-8")))
    p2 = {r["paragraph_id"]: r for r in rows_p2}

    consensus = []
    for r in rows_p1:
        pid = r["paragraph_id"]
        if r["label"] == p2[pid]["label"]:
            consensus.append(
                {
                    "paragraph_id": pid,
                    "label": r["label"],
                    "split": r["split"],
                    "text": r["text"],
                }
            )
    print(f"consensus n={len(consensus):} dist={dict(Counter(c['label'] for c in consensus))}")
    print(
        f"  train={sum(1 for c in consensus if c['split']=='train')} "
        f"test={sum(1 for c in consensus if c['split']=='test')}"
    )

    with (LABELS / "labels_consensus.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["paragraph_id", "label", "annotator", "split", "notes"])
        w.writeheader()
        for c in consensus:
            w.writerow(
                {
                    "paragraph_id": c["paragraph_id"],
                    "label": c["label"],
                    "annotator": "llm-consensus(p1==p2)",
                    "split": c["split"],
                    "notes": "two independent passes agreed; see docs",
                }
            )
    print("wrote labels_consensus.csv")

    cache = json.loads((ROOT / "data/calibration/_emb_cache.json").read_text(encoding="utf-8"))

    def h(t: str) -> str:
        return hashlib.sha256(t.encode("utf-8")).hexdigest()

    emb = np.array([cache[h(c["text"])] for c in consensus])
    surf = np.array([extract_features(c["text"]).as_vector() for c in consensus])
    X = np.hstack([emb, surf])
    y = np.array([LEVELS.index(c["label"]) for c in consensus])
    is_test = np.array([c["split"] == "test" for c in consensus])

    tr, te = np.where(~is_test)[0], np.where(is_test)[0]
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    model = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=5000))
    model.fit(X[tr], y[tr])
    f1 = macro_f1(y[te], model.predict(X[te]))
    print(f"consensus: train={len(tr)} test={len(te)} -> macro-F1={f1:.3f}")

    # 10 random regrouped splits for stability (document-grouped split can't be redone here,
    # so this is a robustness check of the point estimate)
    rng = np.random.default_rng(7)
    scores = []
    for _ in range(10):
        idx = rng.permutation(len(y))
        cut = int(0.7 * len(y))
        m = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=5000))
        m.fit(X[idx[:cut]], y[idx[:cut]])
        scores.append(macro_f1(y[idx[cut:]], m.predict(X[idx[cut:]])))
    print(
        f"10 random 70/30 splits: {np.mean(scores):.3f} ± {np.std(scores):.3f} "
        f"(min {min(scores):.3f})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
