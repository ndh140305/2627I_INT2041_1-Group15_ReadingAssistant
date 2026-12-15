"""Compare feature sets for difficulty classification on the SEMANTIC (LLM) labels.

Evaluates, on the same document-grouped split, trained on labels_llm.csv:
  * surface:  6 surface features -> LR
  * embedding: frozen DeBERTa-v3-xsmall mean-pool 384d -> LR
  * both:      embedding ‖ surface -> LR

Also reports the same three on the rubric labels for contrast. This answers whether
a semantic encoder recovers reading difficulty that surface features miss.

Run (needs torch + transformers + network for weights first time):
    HF_HOME=D:/hf-cache python scripts/experiment_embedding.py
"""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services.difficulty import extract_features  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent.parent
LABELS = ROOT / "data" / "labels"
CACHE = ROOT / "data" / "calibration" / "_emb_cache.json"
ENCODER = "microsoft/deberta-v3-xsmall"
LEVELS = ["easy", "medium", "hard"]


def load(path: Path) -> list[dict]:
    return list(csv.DictReader(path.open(encoding="utf-8")))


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


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_encoder():
    import torch
    from transformers import AutoModel, AutoTokenizer

    torch.set_num_threads(6)
    tok = AutoTokenizer.from_pretrained(ENCODER)
    model = AutoModel.from_pretrained(ENCODER)
    model.eval()

    def embed(texts: list[str]) -> np.ndarray:
        vecs = []
        for start in range(0, len(texts), 16):
            batch = texts[start : start + 16]
            inputs = tok(batch, return_tensors="pt", truncation=True, max_length=512, padding=True)
            with torch.no_grad():
                out = model(**inputs)
            mask = inputs["attention_mask"].unsqueeze(-1)
            summed = (out.last_hidden_state * mask).sum(dim=1)
            counts = mask.sum(dim=1).clamp(min=1)
            vecs.append((summed / counts).cpu().numpy())
        return np.vstack(vecs)

    return embed


def embed_cached(embed, texts: list[str]) -> np.ndarray:
    cache: dict[str, list[float]] = {}
    if CACHE.exists():
        cache = json.loads(CACHE.read_text(encoding="utf-8"))
    missing = [t for t in dict.fromkeys(texts) if _hash(t) not in cache]
    if missing:
        print(f"[embed] computing {len(missing)} new embeddings ...")
        vecs = embed(missing)
        for t, v in zip(missing, vecs, strict=False):
            cache[_hash(t)] = v.tolist()
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_text(json.dumps(cache), encoding="utf-8")
    return np.array([cache[_hash(t)] for t in texts])


def evaluate(embed_fn, rows: list[dict], name: str) -> None:
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    train = [r for r in rows if r["split"] == "train"]
    test = [r for r in rows if r["split"] == "test"]

    def surface(rs):
        return [extract_features(r["text"]).as_vector() for r in rs]

    ytr = [LEVELS.index(r["label"]) for r in train]
    yte = [LEVELS.index(r["label"]) for r in test]

    emb_tr = embed_cached(embed_fn, [r["text"] for r in train])
    emb_te = embed_cached(embed_fn, [r["text"] for r in test])
    surf_tr = np.array(surface(train))
    surf_te = np.array(surface(test))

    for tag, Xtr, Xte in [
        ("surface  ", surf_tr, surf_te),
        ("embedding", emb_tr, emb_te),
        ("both     ", np.hstack([emb_tr, surf_tr]), np.hstack([emb_te, surf_te])),
    ]:
        model = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=5000))
        model.fit(Xtr, ytr)
        pred = list(model.predict(Xte))
        print(f"  [{name}] {tag}: macro-F1={macro_f1(yte, pred):.3f}")


def main() -> int:
    embed_fn = load_encoder()
    print("=== semantic labels (labels_llm.csv) ===")
    evaluate(embed_fn, load(LABELS / "labels_llm.csv"), "llm")
    print("=== rubric labels (labels_final.csv) ===")
    evaluate(embed_fn, load(LABELS / "labels_final.csv"), "rubric")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
