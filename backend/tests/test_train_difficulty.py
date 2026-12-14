"""B6: training the difficulty model on human labels (train_difficulty.py).

Uses a cheap fake feature function instead of DeBERTa, so no torch or network is
needed. These tests check which rows are used, that test rows never reach the
fit, and that hyper-parameters are picked by document-level CV.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import train_difficulty as td  # noqa: E402

COLUMNS = ["paragraph_id", "label", "annotator", "split", "notes", "text"]

# prose sentences of increasing length/complexity so the fake features separate levels
TEXT = {
    "1": "The team walked to the river and looked at the water for a long quiet time today.",
    "2": (
        "The researchers measured the seasonal variation of the river discharge and compared "
        "the observations with historical records collected by the regional authority."
    ),
    "3": (
        "Notwithstanding considerable heterogeneity in hydrological parameterisations, the "
        "researchers quantified anthropogenically induced discharge variability, attributing "
        "approximately seventy percent of interannual fluctuations to upstream regulation."
    ),
}


def _write(path: Path, rows: list[dict]) -> Path:
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        for row in rows:
            writer.writerow({"annotator": "TV2", "notes": "", **row})
    return path


def _rows(docs: dict[str, str]) -> list[dict]:
    rows = []
    for doc, split in docs.items():
        for i, label in enumerate("1122333"):
            rows.append(
                {
                    "paragraph_id": f"{doc}:p{i:03d}",
                    "label": label,
                    "split": split,
                    "text": f"{TEXT[label]} Note {doc} {i}.",
                }
            )
    return rows


def fake_features(text: str) -> list[float]:
    words = text.split()
    return [len(words), sum(len(w) for w in words) / len(words)]


def test_read_skips_unlabelled_rows_and_maps_levels(tmp_path: Path) -> None:
    rows = _rows({"doc01": "train"})
    rows.append({"paragraph_id": "doc01:p099", "label": "", "split": "train", "text": "x"})
    rows.append({"paragraph_id": "doc01:p098", "label": "hard", "split": "train", "text": "y"})
    loaded = td.read_labelled_rows(_write(tmp_path / "l.csv", rows))
    assert len(loaded) == 8
    assert {r.level for r in loaded} == {"easy", "medium", "hard"}
    assert all(r.doc == "doc01" for r in loaded)


def test_read_requires_text(tmp_path: Path) -> None:
    rows = [{"paragraph_id": "doc01:p000", "label": "1", "split": "train", "text": ""}]
    with pytest.raises(ValueError, match="text"):
        td.read_labelled_rows(_write(tmp_path / "l.csv", rows))


def test_document_split_across_train_and_test_is_rejected(tmp_path: Path) -> None:
    rows = _rows({"doc01": "train"})
    rows[0]["split"] = "test"
    loaded = td.read_labelled_rows(_write(tmp_path / "l.csv", rows))
    with pytest.raises(ValueError, match="doc01"):
        td.check_split_by_document(loaded)


def test_train_never_uses_test_rows(tmp_path: Path) -> None:
    rows = _rows({"doc01": "train", "doc02": "train", "doc03": "train", "doc04": "test"})
    loaded = td.read_labelled_rows(_write(tmp_path / "l.csv", rows))
    seen: list[str] = []

    def spy(text: str) -> list[float]:
        seen.append(text)
        return fake_features(text)

    model, info = td.train(loaded, spy)
    assert info["n_train"] == 21
    assert info["train_documents"] == ["doc01", "doc02", "doc03"]
    assert not any("doc04" in text for text in seen)
    assert model.predict([fake_features(TEXT["3"])])[0] == 2


def test_selection_is_leave_one_document_out_over_the_grid(tmp_path: Path) -> None:
    rows = _rows({"doc01": "train", "doc02": "train", "doc03": "train"})
    loaded = td.read_labelled_rows(_write(tmp_path / "l.csv", rows))
    _, info = td.train(loaded, fake_features)
    grid = info["selection"]["grid"]
    assert len(grid) == len(td.C_GRID) * len(td.CLASS_WEIGHTS)
    best = info["selection"]["best"]
    assert best["cv_macro_f1"] == max(r["cv_macro_f1"] for r in grid)


def test_train_requires_every_level(tmp_path: Path) -> None:
    rows = [r for r in _rows({"doc01": "train", "doc02": "train"}) if r["label"] != "1"]
    loaded = td.read_labelled_rows(_write(tmp_path / "l.csv", rows))
    with pytest.raises(ValueError, match="easy"):
        td.train(loaded, fake_features)


def test_artifact_metadata_records_human_source(tmp_path: Path) -> None:
    labels = _write(tmp_path / "labels_TV2.csv", _rows({"doc01": "train", "doc02": "train"}))
    model, info = td.train(td.read_labelled_rows(labels), fake_features)
    out = tmp_path / "calib"
    td.write_artifact(model, info, labels, out, "TV2")
    meta = json.loads((out / "difficulty_v1.json").read_text(encoding="utf-8"))
    assert (out / "model.joblib").exists()
    assert meta["version"] == "v3"
    assert "human labels" in meta["trained_on"] and "TV2" in meta["trained_on"]
    assert meta["class_order"] == ["easy", "medium", "hard"]
    assert len(meta["labels_sha256"]) == 64
