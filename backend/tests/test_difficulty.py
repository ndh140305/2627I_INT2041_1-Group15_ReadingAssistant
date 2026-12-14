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


def test_is_prose_keeps_academic_prose_with_maths() -> None:
    """Regression: real abstracts carry inline maths and still must be coloured."""
    abstract = (
        "Channel estimators at a newly deployed base station usually start from 3GPP stochastic "
        "channel models, which describe no particular street. Ray tracers can simulate real city "
        "layouts instead. We ask whether a channel prior pooled from many ray-traced cities serves "
        "an unseen site better than the 3GPP CDL models, and whether learned estimators are what "
        "make the difference. With Sionna RT on 14 city scenes, LMMSE estimation achieves a gain "
        "of 0.6 dB (0.3–0.5 dB) over the pooled prior."
    )
    section = (
        "3.3 Accuracy and evidence The Born Transformer is level with the softmax model "
        "(Table 1; four test pairs), so the difference is not in the score but in what the "
        "model exposes about why a pair is classified the way it is."
    )
    assert difficulty.is_prose(abstract) is True
    assert difficulty.is_prose(section) is True


def test_is_prose_rejects_layout_fragments() -> None:
    figure_labels = (
        "6 block 2: attention 7 block 2: after attention 8 block 2: MLP homodyne 9 block 2"
    )
    citation_line = (
        "Krish Patel University of Waterloo k77patel@uwaterloo.ca arXiv:2611.05128v1 [cs.LG]"
    )
    formula = "x[n] = 2r cos(ωc)x[n − 1] − r2x[n − 2] + g(u[n] − u[n − 1]). (6)"
    for text in (figure_labels, citation_line, formula):
        assert difficulty.is_prose(text) is False


def test_ties_never_break_the_score_sign_invariant() -> None:
    """§4g: easy must imply score < 0.5 and hard must imply score > 0.5."""
    cases = [
        (1 / 3, 1 / 3, 1 / 3),
        (0.45, 0.10, 0.45),
        (0.10, 0.45, 0.45),
        (0.8, 0.1, 0.1),
        (0.1, 0.1, 0.8),
        (0.1, 0.8, 0.1),
    ]
    for p_e, p_m, p_h in cases:
        out = difficulty.probabilities_to_output(p_e, p_m, p_h, 60, "test")
        level, score = out["intrinsic_level"], out["intrinsic_score"]
        assert level != "easy" or score < 0.5, (p_e, p_m, p_h, level, score)
        assert level != "hard" or score > 0.5, (p_e, p_m, p_h, level, score)


def test_heuristic_fallback_is_not_saturated() -> None:
    """Regression: the old fallback scored 68% of real paragraphs at exactly 1.0."""
    academic = [
        "Channel estimators at a newly deployed base station usually start from 3GPP stochastic "
        "channel models, which describe no particular street. Ray tracers can simulate real city "
        "layouts instead, and the pooled prior is compared against CDL on measured channels.",
        "Reading comprehension depends on many interacting factors that shape how much effort a "
        "reader must invest when working through dense academic material over long sessions.",
    ]
    simple = (
        "The cat sat on the mat and looked at the sky for a long while, then it went to sleep in "
        "the warm sun. The dog ran to the door and barked at the bird in the tree."
    )

    for text in academic:
        out = difficulty.score_paragraph(text)
        assert out["intrinsic_score"] < 0.9999, out["probs"]
        assert out["probs"]["hard"] < 0.999, out["probs"]
    # A trivial text must land on the easy end, i.e. the scale is not stuck at "hard".
    easy = difficulty.score_paragraph(simple)
    assert easy["intrinsic_level"] == "easy", easy["probs"]
    assert easy["intrinsic_score"] < 0.5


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
