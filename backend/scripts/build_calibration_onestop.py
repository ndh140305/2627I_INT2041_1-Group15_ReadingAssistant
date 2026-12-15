"""Build the deployable difficulty artifact: frozen DeBERTa embedding (384d) ‖ 6 surface
features -> LogisticRegression, trained on OneStopEnglish human labels (D-23/D-32).

Writes:
  data/calibration/model.joblib     (scaler + LR, input = 390 dims)
  data/calibration/difficulty_v1.json (metadata, encoder, feature order)

Requires torch + transformers + the OneStopEnglish dump (scripts/fetch_onestop.py).
Run: python scripts/build_calibration_onestop.py
"""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services.difficulty import extract_features  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent.parent
DATA = ROOT / "data" / "external" / "onestop.jsonl"
CALIB = ROOT / "data" / "calibration"
CACHE = CALIB / "_onestop_emb.npz"
ENCODER = "microsoft/deberta-v3-xsmall"
LEVELS = ["easy", "medium", "hard"]  # label 0=Elementary .. 2=Advance


def embed(texts: list[str]) -> np.ndarray:
    if CACHE.exists():
        d = np.load(CACHE)
        if d["n"] == len(texts):
            return d["emb"]
    import torch
    from transformers import AutoModel, AutoTokenizer

    torch.set_num_threads(6)
    tok = AutoTokenizer.from_pretrained(ENCODER)
    model = AutoModel.from_pretrained(ENCODER)
    model.eval()
    out = []
    for s in range(0, len(texts), 16):
        batch = texts[s : s + 16]
        inp = tok(batch, return_tensors="pt", truncation=True, max_length=512, padding=True)
        with torch.no_grad():
            o = model(**inp)
        m = inp["attention_mask"].unsqueeze(-1)
        out.append(((o.last_hidden_state * m).sum(1) / m.sum(1).clamp(min=1)).cpu().numpy())
    emb = np.vstack(out)
    CALIB.mkdir(parents=True, exist_ok=True)
    np.savez(CACHE, emb=emb, n=len(texts))
    return emb


def main() -> int:
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    rows = [json.loads(line) for line in DATA.open(encoding="utf-8")]
    texts = [r["text"] for r in rows]
    y = np.array([r["label"] for r in rows])

    emb = embed(texts)
    surf = np.array([extract_features(t).as_vector() for t in texts])
    X = np.hstack([emb, surf])

    model = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=5000))
    model.fit(X, y)
    CALIB.mkdir(parents=True, exist_ok=True)
    import joblib

    joblib.dump(model, CALIB / "model.joblib")

    meta = {
        "version": "v1",
        "created": date.today().isoformat(),
        "encoder": ENCODER,
        "embedding_dim": int(emb.shape[1]),
        "feature_names": [
            "embedding_384",
            *["n_words", "words_per_sent", "syl_per_word", "poly_share", "long6_share", "ttr"],
        ],
        "class_order": LEVELS,
        "trained_on": "SetFit/onestop_english (human labels, 567 docs, balanced)",
        "confidence_cutoffs": {"low_lt": 0.50, "high_ge": 0.75, "min_words_low": 25},
        "notes": "input = [384 embedding ‖ 6 surface]; inference uses frozen DeBERTa",
    }
    (CALIB / "difficulty_v1.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"[calibrate] trained on {len(y)} docs -> {CALIB / 'model.joblib'} (dim={X.shape[1]})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
