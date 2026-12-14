"""B8.1/B8.2 labelling tools: sampling the 400 paragraphs and annotator agreement.

These tools never assign difficulty labels themselves; they only sample, shuffle,
split and compare the labels two humans wrote.
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import label_agreement as agree  # noqa: E402
import sample_for_labeling as sampler  # noqa: E402


def _docs(tier: str, n_docs: int, n_paragraphs: int) -> list[sampler.SourceDoc]:
    return [
        sampler.SourceDoc(
            doc_id=f"{tier}{d:02d}",
            tier=tier,
            paragraphs=[(i, f"{tier}{d:02d} paragraph {i}") for i in range(n_paragraphs)],
        )
        for d in range(1, n_docs + 1)
    ]


# --- sampling -----------------------------------------------------------------


def test_doc_id_follows_b05_format() -> None:
    assert sampler.doc_id_from_stem("doc03_arxiv_2611.05355") == "doc03"
    assert sampler.doc_id_from_stem("voa12_some_title") == "voa12"
    assert sampler.paragraph_id("doc03", 7) == "doc03:p007"


def test_tier_from_doc_id() -> None:
    assert sampler.tier_of("doc03") == "doc"
    assert sampler.tier_of("voa12") == "voa"


def test_quota_per_tier_is_met_and_spread_over_documents() -> None:
    docs = _docs("doc", 4, 50) + _docs("voa", 10, 40)
    rows = sampler.sample(docs, {"doc": 20, "voa": 30}, seed=1)
    by_tier = {"doc": 0, "voa": 0}
    per_doc: dict[str, int] = {}
    for row in rows:
        by_tier[row.tier] += 1
        per_doc[row.doc_id] = per_doc.get(row.doc_id, 0) + 1
    assert by_tier == {"doc": 20, "voa": 30}
    assert {per_doc[f"doc{d:02d}"] for d in range(1, 5)} == {5}  # 20 over 4 docs
    assert {per_doc[f"voa{d:02d}"] for d in range(1, 11)} == {3}  # 30 over 10 docs


def test_quota_larger_than_available_takes_everything() -> None:
    docs = _docs("doc", 2, 3)
    rows = sampler.sample(docs, {"doc": 100}, seed=1)
    assert len(rows) == 6


def test_sample_is_shuffled_and_deterministic() -> None:
    docs = _docs("doc", 3, 30) + _docs("voa", 3, 30)
    first = [r.paragraph_id for r in sampler.sample(docs, {"doc": 20, "voa": 20}, seed=7)]
    again = [r.paragraph_id for r in sampler.sample(docs, {"doc": 20, "voa": 20}, seed=7)]
    assert first == again
    # not grouped by document or tier: annotators must not read in source order
    assert first != sorted(first)
    tiers = [p[:3] for p in first]
    assert tiers != sorted(tiers)


def test_split_is_by_document_and_test_has_every_tier() -> None:
    docs = _docs("doc", 8, 10) + _docs("voa", 10, 10)
    split = sampler.assign_split(docs, test_share=0.2, seed=3)
    assert set(split.values()) == {"train", "test"}
    test_docs = [d for d, s in split.items() if s == "test"]
    assert any(d.startswith("doc") for d in test_docs)
    assert any(d.startswith("voa") for d in test_docs)
    assert len(test_docs) == 2 + 2  # ceil(0.2 * 8) + ceil(0.2 * 10)


def test_single_document_tier_stays_in_train() -> None:
    split = sampler.assign_split(_docs("doc", 1, 5), test_share=0.2, seed=1)
    assert split == {"doc01": "train"}


def test_annotator_sheet_hides_source_tier_and_split(tmp_path) -> None:
    docs = _docs("doc", 2, 5) + _docs("voa", 2, 5)
    rows = sampler.sample(docs, {"doc": 4, "voa": 4}, seed=1)
    split = sampler.assign_split(docs, test_share=0.5, seed=1)
    sampler.write_outputs(rows, split, tmp_path)

    with (tmp_path / "sheet_blank.csv").open(encoding="utf-8") as handle:
        sheet = list(csv.DictReader(handle))
    assert list(sheet[0].keys()) == ["paragraph_id", "label", "annotator", "notes", "text"]
    assert all(r["label"] == "" for r in sheet)

    with (tmp_path / "sample_manifest.csv").open(encoding="utf-8") as handle:
        manifest = list(csv.DictReader(handle))
    assert {r["paragraph_id"] for r in manifest} == {r["paragraph_id"] for r in sheet}
    assert {"document", "tier", "split", "text"} <= set(manifest[0].keys())


def test_reflowed_text_file_paragraphs(tmp_path) -> None:
    path = tmp_path / "voa01_title.txt"
    path.write_text("First paragraph\nstill first.\n\n\nSecond one.\n", encoding="utf-8")
    assert sampler.paragraphs_from_text(path) == [
        (0, "First paragraph still first."),
        (1, "Second one."),
    ]


# --- agreement ----------------------------------------------------------------


def test_cohen_kappa_perfect_and_chance() -> None:
    assert agree.cohen_kappa(["1", "2", "3"], ["1", "2", "3"]) == pytest.approx(1.0)
    # observed 0.5, expected 0.5 -> kappa 0
    assert agree.cohen_kappa(["1", "1", "2", "2"], ["1", "2", "1", "2"]) == pytest.approx(0.0)


def test_cohen_kappa_known_value() -> None:
    a = ["1"] * 20 + ["2"] * 15 + ["3"] * 15
    b = ["1"] * 17 + ["2"] * 3 + ["2"] * 12 + ["3"] * 3 + ["3"] * 13 + ["1"] * 2
    # po = (17 + 12 + 13) / 50 = 0.84
    # pe = (20*19 + 15*15 + 15*16) / 2500 = 845 / 2500 = 0.338
    assert agree.cohen_kappa(a, b) == pytest.approx((0.84 - 0.338) / (1 - 0.338))


def test_normalise_label() -> None:
    assert agree.normalise_label("easy") == "1"
    assert agree.normalise_label(" 3 ") == "3"
    assert agree.normalise_label("") is None
    with pytest.raises(ValueError):
        agree.normalise_label("4")


def _labels(**rows) -> dict[str, agree.Label]:
    return {pid: agree.Label(label=lab, notes=notes) for pid, (lab, notes) in rows.items()}


def test_compare_lists_disagreements_and_missing_hard_notes() -> None:
    a = _labels(p1=("1", ""), p2=("3", ""), p3=("2", ""), p4=(None, "khong_phai_van_xuoi"))
    b = _labels(p1=("1", ""), p2=("3", "nhieu menh de"), p3=("3", "x"), p4=("2", ""))
    report = agree.compare(a, b)
    assert report.n_both == 3
    assert report.disagreements == ["p3"]
    assert report.hard_without_notes == {"A": ["p2"], "B": []}
    assert report.skipped == ["p4"]


def test_merge_requires_every_disagreement_resolved() -> None:
    a = _labels(p1=("1", ""), p2=("2", ""))
    b = _labels(p1=("1", ""), p2=("3", "x"))
    with pytest.raises(ValueError, match="p2"):
        agree.merge(a, b, adjudicated={})
    merged = agree.merge(a, b, adjudicated=_labels(p2=("3", "chot: 2 menh de long")))
    assert merged == {"p1": agree.Label("1", ""), "p2": agree.Label("3", "chot: 2 menh de long")}


def test_blank_adjudication_row_is_not_a_resolution() -> None:
    a = _labels(p1=("1", ""), p2=("2", ""))
    b = _labels(p1=("1", ""), p2=("3", "x"))
    with pytest.raises(ValueError, match="p2"):
        agree.merge(a, b, adjudicated=_labels(p2=(None, "")))
    # dropping a paragraph on purpose needs a reason in notes
    merged = agree.merge(a, b, adjudicated=_labels(p2=(None, "khong_phai_van_xuoi")))
    assert merged == {"p1": agree.Label("1", "")}


def test_split_level_counts_warns_when_test_misses_a_level() -> None:
    merged = {"p1": agree.Label("1", ""), "p2": agree.Label("3", ""), "p3": agree.Label("2", "")}
    split = {"p1": "test", "p2": "test", "p3": "train"}
    counts, warnings = agree.split_level_counts(merged, split)
    assert counts["test"] == {"1": 1, "2": 0, "3": 1}
    assert any("test" in w and "2" in w for w in warnings)


def test_write_final_labels_has_eval_columns(tmp_path) -> None:
    manifest = {
        "p1": {"document": "doc01", "split": "test", "text": "Some text."},
    }
    out = tmp_path / "labels_human.csv"
    agree.write_final({"p1": agree.Label("2", "")}, manifest, out)
    with out.open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert rows == [
        {
            "paragraph_id": "p1",
            "label": "2",
            "annotator": "adjudicated",
            "split": "test",
            "notes": "",
            "document": "doc01",
            "text": "Some text.",
        }
    ]
