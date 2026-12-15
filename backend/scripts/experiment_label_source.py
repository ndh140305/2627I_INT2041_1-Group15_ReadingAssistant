"""Compare 6-surface-feature LR trained on different label sources, all evaluated on
the SAME held-out split. Answers: do surface features carry the semantic (LLM) signal
that the rubric misses?

Run: python scripts/experiment_label_source.py
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services.difficulty import extract_features  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent.parent
LABELS = ROOT / "data" / "labels"
LEVELS = ["easy", "medium", "hard"]


def load(path: Path) -> list[dict]:
    return list(csv.DictReader(path.open(encoding="utf-8")))


def featurize(rows: list[dict]):
    X = [extract_features(r["text"]).as_vector() for r in rows]
    y = [LEVELS.index(r["label"]) for r in rows]
    return X, y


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


def run(source_file: str) -> None:
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    rows = load(LABELS / source_file)
    train = [r for r in rows if r["split"] == "train"]
    test = [r for r in rows if r["split"] == "test"]
    Xtr, ytr = featurize(train)
    Xte, yte = featurize(test)
    model = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=5000))
    model.fit(Xtr, ytr)
    pred = list(model.predict(Xte))
    score = macro_f1(yte, pred)
    print(f"  train on {source_file}: macro-F1={score:.3f} (train={len(train)}, test={len(test)})")


if __name__ == "__main__":
    print("6 surface features -> LR, evaluated on same held-out split:")
    run("labels_final.csv")  # rubric-derived labels
    run("labels_llm.csv")  # single-LLM semantic labels
