from __future__ import annotations

from app.services.citations import best_match, normalize, similarity, validate_citations

SENTENCES = [
    "The surface structure of a sentence shapes reading effort.",
    "Human labels carry information that formulas miss.",
    "A practical system combines signals to decide when to help.",
]


def test_normalize_strips_punctuation_and_case() -> None:
    assert normalize("  Hello,   World! ") == "hello, world"


def test_similarity_is_high_for_near_copy() -> None:
    assert similarity(SENTENCES[0], SENTENCES[0]) == 1.0
    assert similarity(SENTENCES[0], SENTENCES[0].lower()) > 0.9


def test_best_match_finds_sentence() -> None:
    match = best_match(SENTENCES[1], SENTENCES, threshold=0.7)
    assert match is not None
    idx, score = match
    assert SENTENCES[idx] == SENTENCES[1]
    assert score >= 0.7


def test_validate_requires_every_citation_match() -> None:
    good = [{"quote": SENTENCES[1], "char_start": 0, "char_end": 1}]
    valid, ok = validate_citations(good, SENTENCES, threshold=0.7)
    assert ok and len(valid) == 1

    bad = [
        {
            "quote": "Completely unrelated sentence about cooking pasta.",
            "char_start": 0,
            "char_end": 1,
        }
    ]
    valid, ok = validate_citations(bad, SENTENCES, threshold=0.7)
    assert not ok and valid == []


def test_validate_empty_is_invalid() -> None:
    _, ok = validate_citations([], SENTENCES, threshold=0.7)
    assert ok is False
