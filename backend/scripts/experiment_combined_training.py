"""Compare three training sets for the deployed architecture, evaluated on the
consensus REAL-PDF test split (52 held-out paragraphs, document-grouped split):

  A. OneStopEnglish only (current deployed artifact's training data)
  B. consensus real-PDF labels only
  C. OneStopEnglish + consensus combined

Run: python scripts/experiment_combined_training.py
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


def fit_eval(Xtr, ytr, Xte, yte) -> float:
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    model = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=5000))
    model.fit(Xtr, ytr)
    return macro_f1(yte, model.predict(Xte))


def main() -> int:
    import hashlib

    def h(t: str) -> str:
        return hashlib.sha256(t.encode("utf-8")).hexdigest()

    cache = json.loads((ROOT / "data/calibration/_emb_cache.json").read_text(encoding="utf-8"))

    # OneStopEnglish (567, human labels)
    ose_rows = [
        json.loads(line) for line in (ROOT / "data/external/onestop.jsonl").open(encoding="utf-8")
    ]
    ose_emb = np.load(ROOT / "data/calibration/_onestop_emb.npz")["emb"]
    ose_X = np.hstack(
        [ose_emb, np.array([extract_features(r["text"]).as_vector() for r in ose_rows])]
    )
    ose_y = np.array([r["label"] for r in ose_rows])

    # consensus real PDFs (297; document-grouped split already assigned)
    cons = list(csv.DictReader((ROOT / "data/labels/labels_consensus.csv").open(encoding="utf-8")))
    texts = []
    with (ROOT / "data/labels/labels_llm.csv").open(encoding="utf-8") as fh:
        text_by_id = {r["paragraph_id"]: r["text"] for r in csv.DictReader(fh)}
    for c in cons:
        texts.append(text_by_id[c["paragraph_id"]])
    cons_X = np.hstack(
        [
            np.array([cache[h(t)] for t in texts]),
            np.array([extract_features(t).as_vector() for t in texts]),
        ]
    )
    cons_y = np.array([LEVELS.index(c["label"]) for c in cons])
    cons_test = np.array([c["split"] == "test" for c in cons])
    te = np.where(cons_test)[0]
    tr = np.where(~cons_test)[0]

    print(f"eval set: {len(te)} real-PDF consensus test paragraphs")

    f1_a = fit_eval(ose_X, ose_y, cons_X[te], cons_y[te])
    print(f"A. OneStopEnglish-only        -> macro-F1={f1_a:.3f}")

    f1_b = fit_eval(cons_X[tr], cons_y[tr], cons_X[te], cons_y[te])
    print(f"B. consensus-only ({len(tr)})   -> macro-F1={f1_b:.3f}")

    Xc = np.vstack([ose_X, cons_X[tr]])
    yc = np.concatenate([ose_y, cons_y[tr]])
    f1_c = fit_eval(Xc, yc, cons_X[te], cons_y[te])
    print(f"C. OneStop+consensus ({len(yc)})  -> macro-F1={f1_c:.3f}")

    # also check C still works on OneStopEnglish (its own held-out test)
    ose_test = np.array([r["split"] == "test" for r in ose_rows])
    ote, otr = np.where(ose_test)[0], np.where(~ose_test)[0]
    f1_c_on_ose = fit_eval(
        np.vstack([ose_X[otr], cons_X[tr]]),
        np.concatenate([ose_y[otr], cons_y[tr]]),
        ose_X[ote],
        ose_y[ote],
    )
    print(f"C. evaluated on OneStopEnglish test -> macro-F1={f1_c_on_ose:.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
