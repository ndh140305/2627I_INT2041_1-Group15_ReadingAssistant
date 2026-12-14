from __future__ import annotations

import math
import re
from dataclasses import dataclass

# Unicode letters so Vietnamese/accented words tokenize as one word (is_prose + features).
_WORD_RE = re.compile(r"[^\W\d_]+(?:['-][^\W\d_]+)*", re.UNICODE)
_SYLLABLE_RE = re.compile(r"[aeiouy]+", re.IGNORECASE)

# Confidence cutoffs per docs plan §4g.
LOW_LT = 0.50
HIGH_GE = 0.75
MIN_WORDS_LOW = 25


def words(text: str) -> list[str]:
    return _WORD_RE.findall(text)


def count_syllables(word: str) -> int:
    word = word.lower()
    groups = _SYLLABLE_RE.findall(word)
    n = len(groups)
    if word.endswith("e") and not word.endswith(("le", "ee")) and n > 1:
        n -= 1
    return max(1, n)


@dataclass
class SurfaceFeatures:
    n_words: int
    n_sentences: int
    words_per_sent: float
    syl_per_word: float
    poly_share: float
    long6_share: float
    ttr: float
    fk: float
    fog: float

    def as_vector(self) -> list[float]:
        return [
            float(self.n_words),
            self.words_per_sent,
            self.syl_per_word,
            self.poly_share,
            self.long6_share,
            self.ttr,
        ]


FEATURE_NAMES = ["n_words", "words_per_sent", "syl_per_word", "poly_share", "long6_share", "ttr"]


def _split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return [p for p in parts if p.strip()]


def extract_features(text: str) -> SurfaceFeatures:
    """Pure, IO-free surface features used by both LR paths and reporting."""
    tokens = words(text)
    n_words = len(tokens)
    sentences = _split_sentences(text)
    n_sentences = max(1, len(sentences))

    syllables = sum(count_syllables(w) for w in tokens) if tokens else 0
    polys = sum(1 for w in tokens if count_syllables(w) >= 3)
    long6 = sum(1 for w in tokens if len(w) >= 6)
    types = len({w.lower() for w in tokens})

    words_per_sent = n_words / n_sentences if n_words else 0.0
    syl_per_word = syllables / n_words if n_words else 0.0
    poly_share = polys / n_words if n_words else 0.0
    long6_share = long6 / n_words if n_words else 0.0
    ttr = types / n_words if n_words else 0.0

    fk = 0.39 * words_per_sent + 11.8 * syl_per_word - 15.59 if n_words else 0.0
    fog = 0.4 * (words_per_sent + 100.0 * poly_share) if n_words else 0.0

    return SurfaceFeatures(
        n_words=n_words,
        n_sentences=n_sentences,
        words_per_sent=round(words_per_sent, 4),
        syl_per_word=round(syl_per_word, 4),
        poly_share=round(poly_share, 4),
        long6_share=round(long6_share, 4),
        ttr=round(ttr, 4),
        fk=round(fk, 4),
        fog=round(fog, 4),
    )


# Sentence boundary for the prose test: cheap regex, no spaCy (2/450 paragraphs differ).
_SENTENCE_RE = re.compile(r"[^.!?\n]+(?:[.!?]+|$)")


def is_prose(text: str) -> bool:
    """Reject tables/formulas/figures so they are not coloured (B6.10).

    Thresholds were calibrated on 450 real paragraphs extracted from the corpus
    (``scripts/`` probe): academic prose carries inline maths, citations and
    bracket characters, so a 3% symbol ceiling rejected 91% of real prose. The
    chosen rule keeps 53% (headings, tables, captions and figure labels are the
    remaining 47%) while still rejecting every table/formula sample.
    """
    stripped = text.strip()
    if not stripped:
        return False
    n_words = len(words(stripped))
    if n_words < 15:
        return False
    letters = sum(1 for ch in stripped if ch.isalpha())
    digits = sum(1 for ch in stripped if ch.isdigit())
    symbols = sum(1 for ch in stripped if not ch.isalnum() and not ch.isspace())
    total = len(stripped)
    if total == 0:
        return False
    if letters / total < 0.55:
        return False
    if digits / total > 0.22:
        return False
    if symbols / total > 0.10:
        return False
    # A figure/table row has no sentence-like run of words.
    longest = max(
        (len(words(run)) for run in _SENTENCE_RE.findall(stripped)),
        default=0,
    )
    return longest >= 10


def _surface_probabilities(features: SurfaceFeatures) -> tuple[float, float, float]:
    """Heuristic stand-in for the trained surface+LR model (fallback tier 2).

    Uses the same 6 features the closed LR consumes. Deterministic; bounded to
    sensible difficulty ordering. Replaced transparently when a calibrated
    ``model.joblib`` artifact is available (see difficulty_model.load_predictor).
    """
    fk_n = max(0.0, min(1.0, (features.fk + 1.0) / 20.0))
    fog_n = max(0.0, min(1.0, (features.fog - 3.5) / 15.0))
    poly_n = max(0.0, min(1.0, features.poly_share / 0.4))
    long_n = max(0.0, min(1.0, features.long6_share / 0.6))
    wps_n = max(0.0, min(1.0, (features.words_per_sent - 8.0) / 22.0))
    ttr_n = max(0.0, min(1.0, (features.ttr - 0.4) / 0.4))

    raw = 0.34 * fk_n + 0.26 * fog_n + 0.16 * poly_n + 0.1 * long_n + 0.1 * wps_n + 0.04 * ttr_n
    raw = max(0.0, min(1.0, raw))

    # Three overlapping Gaussians centred at easy/medium/hard.
    # Width matters: the previous (centre distance)² / 0.02 × 4 turned this into a
    # step function, so 68% of real paragraphs scored exactly 1.0 and 86% were
    # "hard". 0.12 keeps the curve smooth while preserving the ordering.
    def logit(center: float) -> float:
        return -((raw - center) ** 2) / (2 * 0.12**2)

    e = math.exp(logit(0.22))
    m_score = math.exp(logit(0.50))
    h = math.exp(logit(0.78))
    total = e + m_score + h
    return e / total, m_score / total, h / total


def probabilities_to_output(
    p_easy: float, p_medium: float, p_hard: float, n_words: int, model_used: str
) -> dict:
    """Apply §4g: level = argmax, score = E[class], confidence bands.

    A tie between easy and hard must not resolve to ``easy``: it would report the
    lowest class while the score sits at the 0.5 midpoint, breaking the §4g
    invariant "easy ⇒ score < 0.5". ``medium`` is the honest class for a tie.
    """
    probs = {"easy": p_easy, "medium": p_medium, "hard": p_hard}
    best = max(probs.values())
    if p_easy == best and p_hard == best:
        level = "medium"
    elif p_easy == best:
        level = "easy"
    elif p_hard == best:
        level = "hard"
    else:
        level = "medium"
    score = 0.5 + (p_hard - p_easy) / 2.0
    score = max(0.0, min(1.0, score))
    maxp = max(p_easy, p_medium, p_hard)
    if n_words < MIN_WORDS_LOW:
        confidence = "low"
    elif maxp < LOW_LT:
        confidence = "low"
    elif maxp < HIGH_GE:
        confidence = "medium"
    else:
        confidence = "high"
    return {
        "intrinsic_score": round(score, 4),
        "intrinsic_level": level,
        "intrinsic_confidence": confidence,
        "model_used": model_used,
        "probs": probs,
    }


def score_paragraph(text: str) -> dict:
    """Score a single paragraph, returning the §4g output plus is_prose."""
    prose = is_prose(text)
    if not prose:
        return {
            "is_prose": False,
            "intrinsic_score": None,
            "intrinsic_level": None,
            "intrinsic_confidence": "na",
            "model_used": "heuristic",
        }
    features = extract_features(text)
    p_e, p_m, p_h = _surface_probabilities(features)
    out = probabilities_to_output(p_e, p_m, p_h, features.n_words, "heuristic")
    out["is_prose"] = True
    return out


def score_paragraphs(texts: list[str]) -> list[dict]:
    return [score_paragraph(t) for t in texts]


def fog_level(text: str) -> str:
    """Ultimate fallback: raw Gunning Fog bucketed by fixed bounds."""
    fog = extract_features(text).fog
    if fog < 12.0:
        return "easy"
    if fog < 16.0:
        return "medium"
    return "hard"


def difficulty_backend() -> str:
    from app.services.difficulty_model import active_backend

    return active_backend()
