"""Build/refresh the difficulty calibration artifact (B6.3/B6.12).

Trains a 3-class Logistic Regression on `data/labels/*.csv` joined with
paragraph text, producing `data/calibration/model.joblib` (scaler + LR) and
`data/calibration/difficulty_v1.json` (metadata). Falls back gracefully when
labels or sklearn are unavailable (inference then uses the surface heuristic).

Usage:
    python scripts/build_calibration.py --check        # verify artifact exists/loads
    python scripts/build_calibration.py --labels-dir data/labels
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services import difficulty  # noqa: E402

LEVELS = ["easy", "medium", "hard"]
_LABEL_MAP = {"1": "easy", "2": "medium", "3": "hard"}
CALIB_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "calibration"


def _collect(labels_dir: Path) -> tuple[list[list[float]], list[int]]:
    """Train only on the adjudicated TRAIN split (avoid annotator duplication + test leakage)."""
    features: list[list[float]] = []
    labels: list[int] = []
    final_path = labels_dir / "labels_final.csv"
    paths = [final_path] if final_path.exists() else sorted(labels_dir.glob("labels_*.csv"))
    for csv_path in paths:
        with csv_path.open(encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                text = row.get("text", "")
                raw_label = (row.get("label") or "").strip().lower()
                label = _LABEL_MAP.get(raw_label, raw_label)
                if not text or label not in LEVELS:
                    continue
                split = (row.get("split") or "train").strip()
                if split != "train":
                    continue
                features.append(difficulty.extract_features(text).as_vector())
                labels.append(LEVELS.index(label))
    return features, labels


def build(labels_dir: Path) -> int:
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    features, labels = _collect(labels_dir)
    if not features:
        print("[calibrate] no labelled rows with text found; nothing to train")
        return 1

    model = make_pipeline(
        StandardScaler(),
        LogisticRegression(C=1.0, max_iter=5000),
    )
    model.fit(features, labels)

    CALIB_DIR.mkdir(parents=True, exist_ok=True)
    import joblib

    joblib.dump(model, CALIB_DIR / "model.joblib")
    metadata = {
        "version": "v1",
        "created": date.today().isoformat(),
        "encoder": "surface-only-fallback",
        "embedding_dim": 0,
        "feature_names": difficulty.FEATURE_NAMES,
        "class_order": LEVELS,
        "confidence_cutoffs": {"low_lt": 0.50, "high_ge": 0.75, "min_words_low": 25},
        "fallback": {
            "shrink": {"alpha_ref_words": 100, "alpha_min": 0.25},
            "fog_bounds": [3.55, 51.60],
        },
        "fit": {"n_labeled": len(labels), "split": "paragraph-level, grouped by document (D-30)"},
    }
    (CALIB_DIR / "difficulty_v1.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"[calibrate] trained on {len(labels)} rows -> {CALIB_DIR / 'model.joblib'}")
    return 0


def check() -> int:
    model_path = CALIB_DIR / "model.joblib"
    if not model_path.exists():
        print(f"[calibrate] artifact missing: {model_path} (surface heuristic will be used)")
        return 0
    try:
        import joblib

        joblib.load(model_path)
        print(f"[calibrate] artifact OK: {model_path}")
        return 0
    except Exception as exc:  # noqa: BLE001
        print(f"[calibrate] artifact failed to load: {exc}")
        return 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Build difficulty calibration artifact")
    parser.add_argument("--labels-dir", default="data/labels")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.check:
        return check()
    return build(Path(args.labels_dir))


if __name__ == "__main__":
    raise SystemExit(main())
