"""Measure how much labeled data is needed: learning curves on both corpora.

For each n_train (stratified, 5 seeds), train the deployed architecture
(DeBERTa embedding 384d || 6 surface features -> LR) and evaluate on a FIXED test split:
  * OneStopEnglish (clean human labels, same-content-rewritten domain)
  * our 600 real PDF paragraphs (single-LLM labels, academic domain)

Run: python scripts/experiment_data_budget.py   (uses cached embeddings, fast)
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services.difficulty import extract_features  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent.parent
LEVELS = ["easy", "medium", "hard"]
SEEDS = [0, 1, 2, 3, 4]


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


def fit(Xtr, ytr, Xte, yte) -> float:
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    model = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=5000))
    model.fit(Xtr, ytr)
    return macro_f1(yte, list(model.predict(Xte)))


def stratified_indices(y: np.ndarray, n: int, rng: np.random.Generator) -> list[int]:
    idx_by_class = {k: np.where(y == k)[0] for k in range(3)}
    per = max(1, n // 3)
    picked: list[int] = []
    for k in range(3):
        pool = idx_by_class[k]
        rng.shuffle(pool)
        picked.extend(pool[:per].tolist())
    while len(picked) < min(n, len(y)):
        rest = np.setdiff1d(np.arange(len(y)), picked)
        picked.append(int(rng.choice(rest)))
    return picked[:n]


def curve(
    name: str, X: np.ndarray, y: np.ndarray, train_mask: np.ndarray, points: list[int]
) -> None:
    tr = np.where(~train_mask)[0]
    te = np.where(train_mask)[0]
    print(f"\n== {name} (train pool={len(tr)}, fixed test={len(te)}) ==")
    print("  n_train | macro-F1 mean ± sd (5 seeds)")
    for n in points:
        n = min(n, len(tr))
        scores = []
        for seed in SEEDS:
            rng = np.random.default_rng(seed)
            idx = stratified_indices(y[tr], n, rng)
            scores.append(fit(X[tr][idx], y[tr][idx], X[te], y[te]))
        print(f"  {n:>7} | {np.mean(scores):.3f} ± {np.std(scores):.3f}")


def load_onestop() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    rows = [
        json.loads(line) for line in (ROOT / "data/external/onestop.jsonl").open(encoding="utf-8")
    ]
    emb = np.load(ROOT / "data/calibration/_onestop_emb.npz")["emb"]
    surf = np.array([extract_features(r["text"]).as_vector() for r in rows])
    X = np.hstack([emb, surf])
    y = np.array([r["label"] for r in rows])
    is_test = np.array([r["split"] == "test" for r in rows])
    return X, y, is_test


def load_real600() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    rows = list(csv.DictReader((ROOT / "data/labels/labels_llm.csv").open(encoding="utf-8")))
    cache = json.loads((ROOT / "data/calibration/_emb_cache.json").read_text(encoding="utf-8"))
    import hashlib

    def h(t: str) -> str:
        return hashlib.sha256(t.encode("utf-8")).hexdigest()

    emb = np.array([cache[h(r["text"])] for r in rows])
    surf = np.array([extract_features(r["text"]).as_vector() for r in rows])
    X = np.hstack([emb, surf])
    y = np.array([LEVELS.index(r["label"]) for r in rows])
    is_test = np.array([r["split"] == "test" for r in rows])
    return X, y, is_test


def main() -> int:
    X, y, te = load_onestop()
    curve("OneStopEnglish (clean human labels)", X, y, te, [30, 60, 120, 192])
    X2, y2, te2 = load_real600()
    curve("600 PDF that (single-LLM labels)", X2, y2, te2, [50, 100, 200, 300, 491])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
