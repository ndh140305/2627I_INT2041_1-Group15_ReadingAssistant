"""Evaluate an artifact on the consensus test split (honest held-out) + length bias."""

from __future__ import annotations

import csv
import glob
import hashlib
import json
import math
import sys
from pathlib import Path

import joblib
import numpy as np

ROOT = Path(__file__).resolve().parent.parent.parent
IMPL = ROOT.parent / "Human-machine interaction-impl"
CALIB = ROOT / "data/calibration"
LEVELS = ["easy", "medium", "hard"]

sys.path.insert(0, str(ROOT / "backend"))


def data_dir() -> Path:
    for cand in (ROOT / "data", IMPL / "data"):
        if (cand / "labels/labels_consensus.csv").exists():
            return cand
    raise SystemExit("no labels found")


def embed_vectors(items: list[dict], cache: dict) -> np.ndarray:
    out = []
    for it in items:
        key = hashlib.sha256(it["text"].encode("utf-8")).hexdigest()
        out.append(cache[key])
    return np.asarray(out, dtype=float)


def macro_f1(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    f1s = []
    for cls in range(3):
        tp = int(((y_pred == cls) & (y_true == cls)).sum())
        fp = int(((y_pred == cls) & (y_true != cls)).sum())
        fn = int(((y_pred != cls) & (y_true == cls)).sum())
        if tp + fp + fn == 0:
            continue
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        f1s.append(2 * prec * rec / (prec + rec) if prec + rec else 0.0)
    return sum(f1s) / len(f1s)


def main() -> None:
    d = data_dir()
    cons = list(csv.DictReader((d / "labels/labels_consensus.csv").open(encoding="utf-8")))
    with (d / "labels/labels_llm.csv").open(encoding="utf-8") as fh:
        text_by_id = {r["paragraph_id"]: r["text"] for r in csv.DictReader(fh)}
    cache = json.loads((CALIB / "_emb_cache.json").read_text(encoding="utf-8"))

    test = [c for c in cons if c["split"] == "test"]
    items = [{"text": text_by_id[c["paragraph_id"]]} for c in test]
    y_true = np.array([LEVELS.index(c["label"]) for c in test])
    emb = embed_vectors(items, cache)

    from app.services.difficulty import extract_features

    feats6 = np.array([extract_features(it["text"]).as_vector() for it in items])
    feats5 = feats6[:, 1:]  # without n_words

    model = joblib.load(CALIB / "model.joblib")
    n = getattr(model, "n_features_in_", None)
    X = np.hstack([emb, feats5 if n == 389 else feats6])
    pred = model.predict(X)
    print("artifact n_features:", n)
    print("test paragraphs:", len(test), "| macro-F1:", round(macro_f1(y_true, pred), 3))
    print("label dist:", {LEVELS[i]: int((y_true == i).sum()) for i in range(3)})
    print("pred  dist:", {LEVELS[i]: int((pred == i).sum()) for i in range(3)})

    # length bias of this artifact on real PDFs (train+test overlap) if available
    from app.services import difficulty_model

    scores, nwords = [], []
    for path in sorted(glob.glob(str(ROOT / "data/raw/*.pdf")))[:5]:
        from app.services.extract import extract_document
        from app.services.segment import segment_blocks

        doc = extract_document(path, max_pages=100)
        for span in segment_blocks(doc.blocks):
            out = difficulty_model.score_paragraph(span.text)
            if out["is_prose"]:
                scores.append(out["intrinsic_score"])
                nwords.append(difficulty_model.difficulty.extract_features(span.text).n_words)
    n2 = len(scores)
    mx, my = sum(scores) / n2, sum(nwords) / n2
    num = sum((a - mx) * (b - my) for a, b in zip(scores, nwords, strict=False))
    dx = math.sqrt(sum((a - mx) ** 2 for a in scores))
    dy = math.sqrt(sum((b - my) ** 2 for b in nwords))
    print("runtime r(score,n_words):", round(num / (dx * dy), 3), "| n =", n2)


if __name__ == "__main__":
    main()
