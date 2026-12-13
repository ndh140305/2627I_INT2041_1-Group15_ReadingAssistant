from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher

_WS = re.compile(r"\s+")


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    text = text.replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"')
    text = _WS.sub(" ", text).strip().lower()
    # strip trailing sentence punctuation for tolerant comparison
    text = text.rstrip(".!?;:,")
    return text


def similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, normalize(a), normalize(b)).ratio()


def best_match(quote: str, candidates: list[str], threshold: float) -> tuple[int, float] | None:
    """Return (index, score) of the best-matching candidate above threshold."""
    best_idx: int | None = None
    best_score = 0.0
    for idx, candidate in enumerate(candidates):
        score = similarity(quote, candidate)
        if score > best_score:
            best_score = score
            best_idx = idx
    if best_idx is None or best_score < threshold:
        return None
    return best_idx, best_score


def validate_citations(
    citations: list[dict], sentence_texts: list[str], threshold: float
) -> tuple[list[dict], bool]:
    """Check each citation quote against source sentences; return (valid_list, ok).

    A content is valid only if it has at least one citation and every citation
    matches a source sentence above the similarity threshold.
    """
    if not citations:
        return [], False
    seen: set[int] = set()
    valid: list[dict] = []
    for citation in citations:
        quote = citation.get("quote", "")
        match = best_match(quote, sentence_texts, threshold)
        if match is None:
            continue
        idx, _score = match
        if idx in seen:
            continue
        seen.add(idx)
        valid.append({**citation, "sentence_ordinal": idx})
    return valid, len(valid) == len(citations) and bool(valid)
