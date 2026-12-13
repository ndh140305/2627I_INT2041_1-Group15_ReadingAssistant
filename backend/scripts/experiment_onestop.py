"""The D-23 experiment on real human labels (OneStopEnglish): can a frozen encoder + LR
classify reading level WITHOUT hand-labeling and WITHOUT fine-tuning?

Trains LogisticRegression (cheap, seconds) on SetFit train split, evaluates on test.
Compares surface (6 features) vs DeBERTa embedding (384d) vs both. Also 10 random
document-grouped-ish splits for stability (train 192 / test 375 as provided).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services.difficulty import extract_features  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent.parent
DATA = ROOT / "data" / "external" / "onestop.jsonl"
CACHE = ROOT / "data" / "calibration" / "_onestop_emb.npz"
ENCODER = "microsoft/deberta-v3-xsmall"


def load() -> list[dict]:
    return [json.loads(line) for line in DATA.open(encoding="utf-8")]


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


def embed_all(texts: list[str]) -> np.ndarray:
    if CACHE.exists():
        data = np.load(CACHE)
        if data["n"] == len(texts):
            return data["emb"]
    import torch
    from transformers import AutoModel, AutoTokenizer

    torch.set_num_threads(6)
    tok = AutoTokenizer.from_pretrained(ENCODER)
    model = AutoModel.from_pretrained(ENCODER)
    model.eval()
    vecs = []
    for start in range(0, len(texts), 16):
        batch = texts[start : start + 16]
        inp = tok(batch, return_tensors="pt", truncation=True, max_length=512, padding=True)
        with torch.no_grad():
            out = model(**inp)
        mask = inp["attention_mask"].unsqueeze(-1)
        pooled = (out.last_hidden_state * mask).sum(1) / mask.sum(1).clamp(min=1)
        vecs.append(pooled.cpu().numpy())
    emb = np.vstack(vecs)
    np.savez(CACHE, emb=emb, n=len(texts))
    return emb


def pred_metrics(Xtr, ytr, Xte, yte) -> float:
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    model = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=5000))
    model.fit(Xtr, ytr)
    return macro_f1(yte, list(model.predict(Xte)))


def main() -> int:
    rows = load()
    texts = [r["text"] for r in rows]
    y = np.array([r["label"] for r in rows])
    split = np.array([r["split"] == "test" for r in rows])

    surf = np.array([extract_features(t).as_vector() for t in texts])
    emb = embed_all(texts)

    tr, te = ~split, split
    print(f"train={tr.sum()} test={te.sum()}")
    for tag, X in [("surface", surf), ("embedding", emb), ("both", np.hstack([emb, surf]))]:
        f1 = pred_metrics(X[tr], y[tr], X[te], y[te])
        print(f"  [{tag:9s}] macro-F1={f1:.3f}")

    # 10 random 64/36 splits for stability (cheap, no fine-tuning)
    rng = np.random.default_rng(42)
    print("10 random splits (macro-F1 mean±sd):")
    for tag, X in [("surface", surf), ("embedding", emb), ("both", np.hstack([emb, surf]))]:
        scores = []
        for _ in range(10):
            idx = rng.permutation(len(y))
            cut = int(0.64 * len(y))
            scores.append(pred_metrics(X[idx[:cut]], y[idx[:cut]], X[idx[cut:]], y[idx[cut:]]))
        print(f"  [{tag:9s}] {np.mean(scores):.3f} ± {np.std(scores):.3f} (min {min(scores):.3f})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
