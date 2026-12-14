from __future__ import annotations

import re
import unicodedata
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


# Only technical symbols count towards the symbol density: Unicode symbol
# categories (Sm/Sc/Sk/So: = + < > ± → ∑ ° ...) plus ASCII markers typical of code
# and formulas. Ordinary punctuation (. , ; : ( ) [ ] quotes dashes %) is part of
# prose: counting it rejected most real paragraphs, since citations and commas
# alone already reach the 3% threshold (530 of 1144 corpus blocks).
_TECH_SYMBOLS = frozenset("{}_@#*\\|^~")
SYMBOL_MAX_SHARE = 0.03

# Block-level patterns that are not reading text even when they look like prose.
# Caption: "Figure 6:", "Table 2.", "Fig. 3 ConvexAD ..." (label + title); a body
# sentence such as "Figure 3 shows ..." continues in lower case and stays prose.
# Case-sensitive on purpose: the title after the label starts with a capital.
_CAPTION_RE = re.compile(
    r"^(?:Fig(?:ure)?|FIG(?:URE)?|Table|TABLE|Algorithm|Listing)\.?\s*[A-Z]?\d+"
    r"(?:\s*[:.|]|\s+[A-Z])"
)
# Numbered reference entry: "[54] Simonne, D., ..." or "[3] K. Black, N. Brown, ...".
_REFERENCE_RE = re.compile(r"^\[\d{1,3}\]\s+(?:(?:[A-Z]\.\s*)+[A-Z]|[A-Z][^\s,]+,\s*[A-Z])")


# Sentence boundary for the prose test: cheap regex, no spaCy (2/450 paragraphs differ).
_SENTENCE_RE = re.compile(r"[^.!?\n]+(?:[.!?]+|$)")
# A table/figure row has no sentence-like run of words (D-36).
MIN_SENTENCE_WORDS = 10


def symbol_count(text: str) -> int:
    """Number of technical symbols (not ordinary punctuation) in ``text``."""
    return sum(1 for ch in text if unicodedata.category(ch).startswith("S") or ch in _TECH_SYMBOLS)


def is_prose(text: str) -> bool:
    """Reject tables/formulas/figures, captions and references (B6.10)."""
    stripped = text.strip()
    if not stripped:
        return False
    n_words = len(words(stripped))
    if n_words < 15:
        return False
    if _CAPTION_RE.match(stripped) or _REFERENCE_RE.match(stripped):
        return False
    letters = sum(1 for ch in stripped if ch.isalpha())
    digits = sum(1 for ch in stripped if ch.isdigit())
    total = len(stripped)
    if letters / total < 0.55:
        return False
    if digits / total > 0.22:
        return False
    if symbol_count(stripped) / total > SYMBOL_MAX_SHARE:
        return False
    longest = max(
        (len(words(run)) for run in _SENTENCE_RE.findall(stripped)),
        default=0,
    )
    return longest >= MIN_SENTENCE_WORDS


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


# --- Fog fallback (plan B6.11): used when no trained model.joblib is available --
# Raw Gunning Fog, shrunk towards the document median for short paragraphs
# (D-16), mapped to a score through the Fog bounds of the plan §5 artifact and
# the level boundaries (fog_score), always confidence "low". The level buckets
# (12 / 16) are the conventional Fog reading-grade boundaries already used by
# eval_f1's Fog baseline; they are not fitted (B8).
FOG_BOUNDS = (3.55, 51.60)
SHRINK_REF_WORDS = 100
SHRINK_MIN_ALPHA = 0.25
FOG_EASY_LT = 12.0
FOG_MEDIUM_LT = 16.0


def fog_score(fog: float) -> float:
    """Fog mapped onto [0, 1] so that the score agrees with the level (§4g).

    Piecewise linear through the Fog bounds and the two level boundaries:
    ``[low, 12] -> [0, 1/3]``, ``[12, 16] -> [1/3, 2/3]``, ``[16, high] -> [2/3, 1]``.
    A single min-max over FOG_BOUNDS put Fog 16 ("hard") at 0.26, so "hard"
    paragraphs were shown with scores below 0.5.
    """
    low, high = FOG_BOUNDS
    knots = ((low, 0.0), (FOG_EASY_LT, 1 / 3), (FOG_MEDIUM_LT, 2 / 3), (high, 1.0))
    if fog <= low:
        return 0.0
    if fog >= high:
        return 1.0
    for (x0, y0), (x1, y1) in zip(knots, knots[1:], strict=False):
        if fog <= x1:
            return round(y0 + (fog - x0) / (x1 - x0) * (y1 - y0), 4)
    return 1.0


def _fog_bucket(fog: float) -> str:
    if fog < FOG_EASY_LT:
        return "easy"
    if fog < FOG_MEDIUM_LT:
        return "medium"
    return "hard"


def shrunk_fog(text: str, document_fog: float | None) -> float:
    """D-16: ``alpha = clamp(n/100, 0.25, 1)``; ``fog_eff = alpha*fog + (1-alpha)*fog_doc``."""
    features = extract_features(text)
    if document_fog is None:
        return features.fog
    alpha = max(SHRINK_MIN_ALPHA, min(1.0, features.n_words / SHRINK_REF_WORDS))
    return alpha * features.fog + (1.0 - alpha) * document_fog


def document_fog(texts: list[str]) -> float | None:
    """Median Fog over the prose paragraphs of a document (None if there are none)."""
    fogs = sorted(extract_features(t).fog for t in texts if is_prose(t))
    if not fogs:
        return None
    middle = len(fogs) // 2
    return fogs[middle] if len(fogs) % 2 else (fogs[middle - 1] + fogs[middle]) / 2


def score_paragraph(text: str, document_fog: float | None = None) -> dict:
    """Fog fallback output for one paragraph (§4g fields plus is_prose)."""
    if not is_prose(text):
        return {
            "is_prose": False,
            "intrinsic_score": None,
            "intrinsic_level": None,
            "intrinsic_confidence": "na",
            "model_used": "fog",
        }
    fog = shrunk_fog(text, document_fog)
    return {
        "is_prose": True,
        "intrinsic_score": fog_score(fog),
        "intrinsic_level": _fog_bucket(fog),
        "intrinsic_confidence": "low",
        "model_used": "fog",
    }


def score_paragraphs(texts: list[str]) -> list[dict]:
    doc_fog = document_fog(texts)
    return [score_paragraph(t, doc_fog) for t in texts]


def fog_level(text: str) -> str:
    """Raw (unshrunk) Gunning Fog level; the Fog baseline of eval_f1."""
    return _fog_bucket(extract_features(text).fog)


def difficulty_backend() -> str:
    from app.services.difficulty_model import active_backend

    return active_backend()
