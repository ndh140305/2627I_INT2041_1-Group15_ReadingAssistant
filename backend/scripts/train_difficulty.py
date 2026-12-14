"""Train the difficulty model on HUMAN labels (B6, D-23).

Input is a labelling sheet such as ``data/labels/labels_TV2.csv``
(``paragraph_id,label,annotator,split,notes,text``). Only rows with
``split=train`` are used to fit; ``split=test`` rows are never seen here and stay
for ``eval_f1.py`` (D-30: the split is by document, so no test document leaks).

Model (unchanged from D-23): frozen ``microsoft/deberta-v3-xsmall`` mean-pooled
embedding (384) || 6 surface features -> StandardScaler -> 3-class
LogisticRegression. The embedding is computed with the app's own
``difficulty_model._embed`` so training and serving use the same vectors.

The regularisation ``C`` and ``class_weight`` are chosen by leave-one-document-out
cross-validation on the train documents only (macro-F1), never on test.

Rows are skipped when the label is empty (not rated / not prose) or when the
app's ``is_prose`` says the paragraph is not prose (the app never scores those).

Writes ``model.joblib`` and ``difficulty_v1.json`` into ``--out`` (default
``data/calibration``). Usage (from backend/):

    python scripts/train_difficulty.py --labels ../data/labels/labels_TV2.csv
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

ROOT = Path(__file__).resolve().parents[2]
LEVELS = ["easy", "medium", "hard"]
_LABEL_MAP = {"1": "easy", "2": "medium", "3": "hard"} | {lvl: lvl for lvl in LEVELS}
C_GRID = (0.01, 0.03, 0.1, 0.3, 1.0)
CLASS_WEIGHTS: tuple[str | None, ...] = (None, "balanced")


@dataclass(frozen=True)
class LabelledRow:
    paragraph_id: str
    doc: str
    split: str
    level: str
    text: str


def read_labelled_rows(path: Path) -> list[LabelledRow]:
    """Rows with a 1/2/3 (or easy/medium/hard) label; empty labels are skipped."""
    rows = []
    with path.open(encoding="utf-8-sig", newline="") as handle:
        for raw in csv.DictReader(handle):
            level = _LABEL_MAP.get((raw.get("label") or "").strip().lower())
            if level is None:
                continue
            pid = raw["paragraph_id"].strip()
            rows.append(
                LabelledRow(
                    paragraph_id=pid,
                    doc=pid.rsplit(":p", 1)[0],
                    split=(raw.get("split") or "").strip().lower(),
                    level=level,
                    text=raw.get("text") or "",
                )
            )
    missing_text = [r.paragraph_id for r in rows if not r.text]
    if missing_text:
        raise ValueError(f"rows without text (need the text column): {missing_text[:5]}")
    bad_split = sorted({r.split for r in rows} - {"train", "test"})
    if bad_split:
        raise ValueError(f"split must be train/test, got {bad_split}")
    return rows


def check_split_by_document(rows: Sequence[LabelledRow]) -> None:
    """D-30: a document is wholly train or wholly test."""
    splits: dict[str, set[str]] = {}
    for row in rows:
        splits.setdefault(row.doc, set()).add(row.split)
    mixed = sorted(doc for doc, s in splits.items() if len(s) > 1)
    if mixed:
        raise ValueError(f"documents split across train and test: {mixed}")


def _macro_f1(y_true: Sequence[str], y_pred: Sequence[str]) -> float:
    from sklearn.metrics import f1_score

    return float(f1_score(y_true, y_pred, labels=LEVELS, average="macro", zero_division=0))


def _make_model(c: float, class_weight: str | None):
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    return make_pipeline(
        StandardScaler(),
        LogisticRegression(C=c, class_weight=class_weight, max_iter=5000),
    )


def select_hyperparameters(X, y: Sequence[int], groups: Sequence[str]) -> dict:
    """Leave-one-document-out CV over ``C_GRID`` x ``CLASS_WEIGHTS`` (train only).

    Predictions of all folds are pooled before computing macro-F1, so a document
    with few paragraphs of one level does not produce an undefined per-fold F1.
    Ties go to the smaller ``C`` (stronger regularisation) for this small dataset.
    """
    import warnings

    import numpy as np
    from scipy.optimize import OptimizeWarning
    from sklearn.model_selection import LeaveOneGroupOut

    # sklearn passes "iprint" to scipy's lbfgs; newer scipy warns it is unknown (harmless)
    warnings.filterwarnings("ignore", message="Unknown solver options", category=OptimizeWarning)

    y = np.asarray(y)
    results = []
    for class_weight in CLASS_WEIGHTS:
        for c in C_GRID:
            pred = np.empty_like(y)
            for tr, va in LeaveOneGroupOut().split(X, y, groups):
                model = _make_model(c, class_weight).fit(X[tr], y[tr])
                pred[va] = model.predict(X[va])
            score = _macro_f1([LEVELS[i] for i in y], [LEVELS[i] for i in pred])
            results.append({"C": c, "class_weight": class_weight, "cv_macro_f1": round(score, 4)})
    best = max(results, key=lambda r: (r["cv_macro_f1"], -r["C"]))
    return {"best": best, "grid": results}


def deberta_features() -> Callable[[str], list[float]]:
    """Feature function identical to serving: embedding (384) || 6 surface features."""
    from app.services import difficulty, difficulty_model

    encoder = difficulty_model._try_load_encoder()
    if encoder is None:
        raise RuntimeError("DeBERTa encoder unavailable (need torch + transformers + weights)")
    difficulty_model._state["encoder"] = encoder

    def featurise(text: str) -> list[float]:
        embedding = difficulty_model._embed(text)
        if embedding is None:
            raise RuntimeError("embedding failed")
        return embedding + difficulty.extract_features(text).as_vector()

    return featurise


def train(
    rows: Sequence[LabelledRow], featurise: Callable[[str], list[float]], *, prose_only=True
) -> tuple[object, dict]:
    import numpy as np

    from app.services.difficulty import is_prose

    train_rows = [r for r in rows if r.split == "train" and (not prose_only or is_prose(r.text))]
    counts = Counter(r.level for r in train_rows)
    missing = [lvl for lvl in LEVELS if counts[lvl] == 0]
    if missing:
        raise ValueError(f"train split has no paragraph labelled {missing}")
    X = np.asarray([featurise(r.text) for r in train_rows], dtype=float)
    y = [LEVELS.index(r.level) for r in train_rows]
    groups = [r.doc for r in train_rows]
    selection = select_hyperparameters(X, y, groups)
    best = selection["best"]
    model = _make_model(best["C"], best["class_weight"]).fit(X, np.asarray(y))
    info = {
        "n_train": len(train_rows),
        "train_level_counts": {lvl: counts[lvl] for lvl in LEVELS},
        "train_documents": sorted(set(groups)),
        "selection": selection,
    }
    return model, info


def write_artifact(model, info: dict, labels: Path, out: Path, annotator: str) -> None:
    import joblib

    out.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, out / "model.joblib")
    sha = hashlib.sha256(labels.read_bytes()).hexdigest()
    best = info["selection"]["best"]
    meta = {
        "version": "v3",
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
            f"{labels.name} (human labels, annotator {annotator}), split=train only: "
            f"{info['n_train']} prose paragraphs from {', '.join(info['train_documents'])}"
        ),
        "labels_sha256": sha,
        "train_level_counts": info["train_level_counts"],
        "hyperparameters": {"C": best["C"], "class_weight": best["class_weight"]},
        "cv": {
            "method": "leave-one-document-out on train documents, pooled macro-F1",
            "best_macro_f1": best["cv_macro_f1"],
            "grid": info["selection"]["grid"],
        },
        "held_out_eval": "run scripts/eval_f1.py --labels <same file> --split test",
        "confidence_cutoffs": {"low_lt": 0.50, "high_ge": 0.75, "min_words_low": 25},
        "notes": (
            "input = [384 embedding || 6 surface]; frozen DeBERTa; replaces v2, which was "
            "trained on OneStopEnglish + LLM consensus labels (not human)"
        ),
    }
    (out / "difficulty_v1.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--labels", type=Path, default=ROOT / "data/labels/labels_TV2.csv")
    parser.add_argument("--out", type=Path, default=ROOT / "data/calibration")
    args = parser.parse_args(argv)

    rows = read_labelled_rows(args.labels)
    check_split_by_document(rows)
    with args.labels.open(encoding="utf-8-sig", newline="") as handle:
        annotators = {(r.get("annotator") or "").strip() for r in csv.DictReader(handle)}
    annotator = ",".join(sorted(a for a in annotators if a)) or "unknown"

    model, info = train(rows, deberta_features())
    write_artifact(model, info, args.labels, args.out, annotator)

    best = info["selection"]["best"]
    print(
        f"[train] {args.labels.name}: {info['n_train']} train paragraphs "
        f"{info['train_level_counts']}"
    )
    for result in info["selection"]["grid"]:
        print(
            f"  C={result['C']:<5} class_weight={str(result['class_weight']):<8} "
            f"LODO macro-F1={result['cv_macro_f1']:.3f}"
        )
    print(
        f"[train] chosen C={best['C']} class_weight={best['class_weight']} "
        f"(CV {best['cv_macro_f1']:.3f}) -> {args.out / 'model.joblib'}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
