"""Build deployable artifact v2: DeBERTa embedding (384d) || 6 surface features -> LR,
trained on OneStopEnglish (567 human-labelled) + consensus real-PDF labels (245,
two-pass agreement, train split only). Keeps both domains calibrated.

Writes data/calibration/model.joblib + difficulty_v1.json (updated metadata).

Run: python scripts/build_calibration_v2.py
"""

from __future__ import annotations

import csv
import json
import sys
from datetime import date
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services.difficulty import extract_features  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent.parent
CALIB = ROOT / "data/calibration"
LEVELS = ["easy", "medium", "hard"]


def main() -> int:
    import hashlib

    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    def h(t: str) -> str:
        return hashlib.sha256(t.encode("utf-8")).hexdigest()

    # OneStopEnglish (all 567, human labels)
    ose_rows = [
        json.loads(line) for line in (ROOT / "data/external/onestop.jsonl").open(encoding="utf-8")
    ]
    ose_emb = np.load(CALIB / "_onestop_emb.npz")["emb"]
    X_ose = np.hstack(
        [ose_emb, np.array([extract_features(r["text"]).as_vector() for r in ose_rows])]
    )
    y_ose = np.array([r["label"] for r in ose_rows])

    # consensus real-PDF labels, TRAIN SPLIT ONLY (test stays held out for honest eval)
    cons = list(csv.DictReader((ROOT / "data/labels/labels_consensus.csv").open(encoding="utf-8")))
    with (ROOT / "data/labels/labels_llm.csv").open(encoding="utf-8") as fh:
        text_by_id = {r["paragraph_id"]: r["text"] for r in csv.DictReader(fh)}
    cache = json.loads((CALIB / "_emb_cache.json").read_text(encoding="utf-8"))
    tr_cons = [c for c in cons if c["split"] == "train"]
    X_cons = np.hstack(
        [
            np.array([cache[h(text_by_id[c["paragraph_id"]])] for c in tr_cons]),
            np.array(
                [extract_features(text_by_id[c["paragraph_id"]]).as_vector() for c in tr_cons]
            ),
        ]
    )
    y_cons = np.array([LEVELS.index(c["label"]) for c in tr_cons])

    X = np.vstack([X_ose, X_cons])
    y = np.concatenate([y_ose, y_cons])
    model = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=5000))
    model.fit(X, y)

    import joblib

    joblib.dump(model, CALIB / "model.joblib")

    meta = {
        "version": "v2",
        "created": date.today().isoformat(),
        "encoder": "microsoft/deberta-v3-xsmall",
        "embedding_dim": 384,
        "feature_names": [
            "embedding_384",
            "n_words",
            "words_per_sent",
            "syl_per_word",
            "poly_share",
            "long6_share",
            "ttr",
        ],
        "class_order": LEVELS,
        "trained_on": (
            "SetFit/onestop_english (567 docs, human labels) + "
            "labels_consensus.csv train split (245 real-PDF paragraphs, two-pass LLM agreement)"
        ),
        "held_out_eval": {
            "real_pdf_consensus_test_52": 0.690,
            "onestop_english_test": 0.944,
        },
        "confidence_cutoffs": {"low_lt": 0.50, "high_ge": 0.75, "min_words_low": 25},
        "notes": (
            "input = [384 embedding || 6 surface]; frozen DeBERTa; "
            "labels are LLM two-pass consensus, NOT human-annotated (see data/corpus_sources.md)"
        ),
    }
    (CALIB / "difficulty_v1.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(
        f"trained on {len(y)} samples "
        f"({len(y_ose)} OneStop + {len(y_cons)} consensus) -> model.joblib (v2)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
