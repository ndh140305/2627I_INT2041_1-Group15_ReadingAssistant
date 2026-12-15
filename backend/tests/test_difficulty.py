from __future__ import annotations

import statistics

import pytest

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
    """Regression: the old fallback scored 68% of real paragraphs at exactly 1.0.

    The no-model tier is now raw Fog (B6.11, D-29), which has no class
    probabilities; the invariant checked is the same: not saturated, and a
    trivial text lands on the easy end.
    """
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
        assert out["model_used"] == "fog", out
        assert 0.0 < out["intrinsic_score"] < 0.9999, out
    # A trivial text must land on the easy end, i.e. the scale is not stuck at "hard".
    easy = difficulty.score_paragraph(simple)
    assert easy["intrinsic_level"] == "easy", easy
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


# --- is_prose on real academic prose (B6.10) ----------------------------------
# Sentences below are taken from the corpus PDFs (data/raw). Ordinary punctuation
# such as citations, parentheses and commas must not make prose look like a table.

REAL_PROSE = [
    # doc07
    "We find that the emergent misalignment effect is weak for the smaller Qwen3-4B "
    "model; we therefore focus on GPT-OSS-20B (Table 3), which shows the effect clearly "
    "across three seeds, and we report the mean and standard deviation of each run.",
    # doc02, with an author-year citation
    "Multiscale pose feedback. Following keypoint-based pose representations (Portela et "
    "al., 2025), three noncollinear local keypoints are attached to the end-effector, and "
    "their errors are expressed at two scales so that both large and small motions count.",
    # doc04, numeric citations in brackets
    "Channel estimators at a newly deployed base station usually start from 3GPP "
    "stochastic channel models [1, 2], which describe no particular street; we ask whether "
    "a prior pooled from many ray-traced cities [3]-[5] serves an unseen site better.",
]


def test_real_academic_prose_is_prose() -> None:
    for text in REAL_PROSE:
        assert difficulty.is_prose(text) is True, text


def test_ordinary_punctuation_is_not_a_symbol() -> None:
    assert difficulty.symbol_count("Hello, world (see [3]); it's 95% - done: “yes”.") == 0
    assert difficulty.symbol_count("x = a + b ± c → ∑ θ") == 5  # = + ± → ∑ (θ is a letter)
    assert difficulty.symbol_count("<|start|>{choice_A}") == 7  # < | | > { _ }


def test_formula_and_code_heavy_text_is_not_prose() -> None:
    formula = (
        "Algorithm 1 Dykstra projection Require: u∗∶= (η∗, ρ∗, p∗), v∗, tol, nlin Ensure: "
        "u=∶(η, ρ, p) satisfying (1b)-(1d) while ∥u − u∗∥ > tol do u ← P(u + v) end while"
    )
    template = (
        "Base MCQ prompt template {question_stem} (A) {choice_A} (B) {choice_B} (C) "
        "{choice_C} ... (K) {choice_K} Answer with a single letter <|start|>assistant"
    )
    assert difficulty.is_prose(formula) is False
    assert difficulty.is_prose(template) is False


def test_captions_are_not_prose() -> None:
    captions = [
        "Table 6: BOB optimized per-session held-out test parameters per subject (N). AR "
        "Order (p), context duration (C), center frequency and bandwidth for every subject.",
        "Figure 6: Theta benchmark performance across 20 participants. (A) Held-out phase "
        "accuracy. Points represent participants and lines connect the same participant.",
        "Fig. 3 ConvexAD robustness on low-photon and low-coherence BCDI. a BCDI data "
        "centred on the Bragg peak, shown for several photon counts and coherence levels.",
    ]
    for caption in captions:
        assert difficulty.is_prose(caption) is False, caption


def test_sentence_starting_with_figure_reference_is_prose() -> None:
    text = (
        "Figure 3 shows that the pooled prior sits about 0.6 dB from a site-trained "
        "estimator with no site measurements, which is about what the generic model "
        "reaches only after fifty measurements at the new site."
    )
    assert difficulty.is_prose(text) is True


def test_reference_entries_are_not_prose() -> None:
    entries = [
        "[54] Simonne, D., Hultquist, R., Zhao, J., Resta, A., Jossou, E.: X-ray irradiation "
        "induced strain relaxation of dewetted nanoparticles. Journal of Applied Physics (2024)",
        "[3] K. Black, N. Brown, D. Driess, A. Esmail, M. Equi, C. Finn, N. Fusai, L. Groom, "
        "K. Hausman, B. Ichter, et al. A vision-language-action flow model for robot control.",
    ]
    for entry in entries:
        assert difficulty.is_prose(entry) is False, entry


def test_bracket_citation_at_start_of_sentence_is_prose() -> None:
    text = (
        "[12] showed that the same filter can be tuned per subject, and we follow that idea "
        "here while keeping the evaluation protocol fixed across all of the compared methods."
    )
    assert difficulty.is_prose(text) is True


# --- Fog fallback tier (B6.11, D-16, D-29) -------------------------------------

EASY = (
    "The cat sat on the mat. It was a warm day. The sun was out and the sky was blue. "
    "We went to the park and had a nice time with our friends and our dog."
)
HARD = (
    "Notwithstanding considerable methodological heterogeneity, contemporary "
    "investigations consistently demonstrate that morphological complexity, "
    "syntactic embedding, and terminological unfamiliarity jointly determine the "
    "comprehensibility of specialised academic exposition for intermediate readers."
)


def test_fog_fallback_output_follows_the_contract() -> None:
    result = difficulty.score_paragraph(HARD)
    assert result["model_used"] == "fog"
    assert result["intrinsic_confidence"] == "low"  # B6.11: Fog is always low confidence
    assert result["intrinsic_level"] in {"easy", "medium", "hard"}
    assert 0.0 <= result["intrinsic_score"] <= 1.0


def test_fog_fallback_ranks_harder_text_higher() -> None:
    easy = difficulty.score_paragraph(EASY)
    hard = difficulty.score_paragraph(HARD)
    assert hard["intrinsic_score"] > easy["intrinsic_score"]
    assert easy["intrinsic_level"] == "easy"
    assert hard["intrinsic_level"] == "hard"


def test_fog_score_is_min_max_over_plan_bounds() -> None:
    low, high = difficulty.FOG_BOUNDS
    assert difficulty.fog_score(low) == 0.0
    assert difficulty.fog_score(high) == 1.0
    assert difficulty.fog_score(low - 5) == 0.0
    assert difficulty.fog_score(high + 5) == 1.0


def test_short_paragraph_fog_is_shrunk_towards_document_median() -> None:
    """D-16: alpha = clamp(n/100, 0.25, 1); fog_eff = a*fog + (1-a)*fog_doc."""
    fog_para = difficulty.extract_features(HARD).fog
    n_words = difficulty.extract_features(HARD).n_words
    alpha = max(0.25, min(1.0, n_words / 100))
    expected = alpha * fog_para + (1 - alpha) * 10.0
    assert difficulty.shrunk_fog(HARD, document_fog=10.0) == pytest.approx(expected)
    assert difficulty.shrunk_fog(HARD, document_fog=None) == pytest.approx(fog_para)


def test_score_paragraphs_uses_document_median_of_prose_only() -> None:
    texts = [EASY, HARD, "12 34 56 78 90 % % % ± ± ± 1 2 3"]
    prose_fogs = [difficulty.extract_features(t).fog for t in (EASY, HARD)]
    assert difficulty.document_fog(texts) == pytest.approx(statistics.median(prose_fogs))
    assert difficulty.document_fog(["12 34 56 % % %"]) is None
    results = difficulty.score_paragraphs(texts)
    assert results[2]["is_prose"] is False
    assert results[2]["model_used"] == "fog"
    assert all(r["model_used"] == "fog" for r in results)


def test_fog_score_agrees_with_fog_level() -> None:
    """§4g: easy ⇒ score < 0.5, hard ⇒ score > 0.5, also on the Fog tier.

    Regression: a linear map over FOG_BOUNDS put the "hard" boundary (Fog 16) at
    score 0.26, so the reader showed "Khó · 0.28" (found running the app).
    """
    low, high = difficulty.FOG_BOUNDS
    fogs = [low + i * (high - low) / 400 for i in range(401)]
    for fog in fogs:
        level, score = difficulty._fog_bucket(fog), difficulty.fog_score(fog)
        assert level != "easy" or score < 0.5, (fog, level, score)
        assert level != "hard" or score > 0.5, (fog, level, score)
    scores = [difficulty.fog_score(f) for f in fogs]
    assert scores == sorted(scores)  # still monotonic
    assert difficulty.fog_score(difficulty.FOG_EASY_LT) == round(1 / 3, 4)
    assert difficulty.fog_score(difficulty.FOG_MEDIUM_LT) == round(2 / 3, 4)
