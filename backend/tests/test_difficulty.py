from __future__ import annotations

from app.services import difficulty


def test_features_have_all_keys() -> None:
    features = difficulty.extract_features(
        "The quick brown fox jumps over the lazy dog. Reading is a complex cognitive task."
    )
    vector = features.as_vector()
    assert len(vector) == 6
    assert features.n_words > 0


def test_is_prose_detects_tables() -> None:
    prose = (
        "Reading comprehension depends on many interacting factors that shape how much effort "
        "a reader must invest when working through dense academic material."
    )
    table = "SFT 57.2 ± 1.7% 51.1 ± 1.9% 62.0 ± 2.3% 99.1 88.2 77.3 12.5 44.6"
    assert difficulty.is_prose(prose) is True
    assert difficulty.is_prose(table) is False
    assert difficulty.is_prose("Too short.") is False


def test_score_range_and_argmax_consistency() -> None:
    text = (
        "The experiment demonstrates that Bayesian optimization of biquad filter parameters "
        "improves phase estimation accuracy across heterogeneous recordings substantially."
    )
    result = difficulty.score_paragraph(text)
    assert result["is_prose"] is True
    assert 0.0 <= result["intrinsic_score"] <= 1.0
    assert result["intrinsic_level"] in {"easy", "medium", "hard"}
    assert result["intrinsic_confidence"] in {"low", "medium", "high"}


def test_non_prose_outputs_null() -> None:
    result = difficulty.score_paragraph("12 34 56 78 90 % % % ± ± ± 1 2 3")
    assert result["is_prose"] is False
    assert result["intrinsic_score"] is None
    assert result["intrinsic_level"] is None
    assert result["intrinsic_confidence"] == "na"


def test_deterministic() -> None:
    text = "A deterministic scoring function returns identical output for identical input."
    a = difficulty.score_paragraph(text)
    b = difficulty.score_paragraph(text)
    assert a == b


def test_short_paragraph_confidence_low() -> None:
    out = difficulty.probabilities_to_output(0.4, 0.3, 0.3, n_words=10, model_used="surface+lr")
    assert out["intrinsic_confidence"] == "low"


def test_score_sign_matches_probability_difference() -> None:
    hard = difficulty.probabilities_to_output(0.1, 0.2, 0.7, n_words=100, model_used="surface+lr")
    easy = difficulty.probabilities_to_output(0.7, 0.2, 0.1, n_words=100, model_used="surface+lr")
    assert hard["intrinsic_score"] > 0.5 > easy["intrinsic_score"]
    assert hard["intrinsic_level"] == "hard"
    assert easy["intrinsic_level"] == "easy"
