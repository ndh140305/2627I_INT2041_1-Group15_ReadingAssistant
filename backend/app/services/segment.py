from __future__ import annotations

import re
from dataclasses import dataclass, field

_SENTENCE_BOUNDARY = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(\[])")

# Abbreviations that end in a period but do not end a sentence (docs B6 quality).
_ABBREVIATIONS = {
    "e.g.",
    "i.e.",
    "et al.",
    "fig.",
    "figs.",
    "eq.",
    "vs.",
    "cf.",
    "dr.",
    "mr.",
    "mrs.",
    "ms.",
    "prof.",
    "no.",
    "pp.",
    "sec.",
    "al.",
}


def _preceding_token(text: str, position: int) -> str:
    """The whitespace-delimited token immediately before ``position``."""
    head = text[:position].rstrip()
    if not head:
        return ""
    token = head.split()[-1] if head.split() else ""
    return token.lower()


def _is_abbreviation_boundary(text: str, position: int) -> bool:
    token = _preceding_token(text, position)
    if token in _ABBREVIATIONS:
        return True
    # single-letter initials like "J." followed by a name are not sentence ends
    return len(token) == 2 and token[0].isalpha() and token[1] == "."


@dataclass
class SentenceSpan:
    text: str
    char_start: int
    char_end: int


@dataclass
class ParagraphSpan:
    text: str
    char_start: int
    char_end: int
    sentences: list[SentenceSpan]
    page_no: int = 1
    bbox: tuple[float, float, float, float] | None = None
    page_width: float = 0.0
    page_height: float = 0.0
    # every fragment when the paragraph continues across a page/column break
    parts: list[dict] = field(default_factory=list)


_nlp = None
_nlp_failed = False


def _get_nlp():
    """Lazily load spaCy ``en_core_web_sm``; return None if unavailable."""
    global _nlp, _nlp_failed
    if _nlp is not None or _nlp_failed:
        return _nlp
    try:
        import spacy

        _nlp = spacy.load(
            "en_core_web_sm", disable=["ner", "lemmatizer", "tagger", "attribute_ruler"]
        )
        _nlp.max_length = 2_000_000
    except Exception:  # noqa: BLE001 - model not installed -> regex fallback
        _nlp_failed = True
        _nlp = None
    return _nlp


def _split_sentences_spacy(text: str) -> list[SentenceSpan]:
    nlp = _get_nlp()
    if nlp is None:
        return []
    doc = nlp(text)
    spans: list[SentenceSpan] = []
    for sent in doc.sents:
        segment = sent.text.strip()
        if not segment:
            continue
        start = sent.start_char + (len(sent.text) - len(sent.text.lstrip()))
        spans.append(SentenceSpan(text=segment, char_start=start, char_end=start + len(segment)))
    return spans


def split_sentences(text: str) -> list[SentenceSpan]:
    """Split into sentences with character offsets relative to the paragraph.

    Uses spaCy's statistical sentencizer (handles "e.g.", "et al.", "Fig." and
    initials correctly) and falls back to a regex + abbreviation list when the
    model is unavailable, so behaviour is stable in minimal environments.
    """
    if text.strip():
        spacy_spans = _split_sentences_spacy(text)
        if spacy_spans:
            return spacy_spans
    return _split_sentences_regex(text)


def _split_sentences_regex(text: str) -> list[SentenceSpan]:
    spans: list[SentenceSpan] = []
    cursor = 0
    for match in _SENTENCE_BOUNDARY.finditer(text):
        if _is_abbreviation_boundary(text, match.start()):
            continue
        end = match.start()
        segment = text[cursor:end].strip()
        if segment:
            start = cursor + (len(text[cursor:end]) - len(text[cursor:end].lstrip()))
            spans.append(
                SentenceSpan(text=segment, char_start=start, char_end=start + len(segment))
            )
        cursor = match.end()
    tail = text[cursor:].strip()
    if tail:
        start = cursor + (len(text[cursor:]) - len(text[cursor:].lstrip()))
        spans.append(SentenceSpan(text=tail, char_start=start, char_end=start + len(tail)))
    if not spans and text.strip():
        stripped = text.strip()
        start = text.find(stripped)
        spans.append(SentenceSpan(text=stripped, char_start=start, char_end=start + len(stripped)))
    return spans


def segment_blocks(blocks) -> list[ParagraphSpan]:
    """Turn extracted text blocks into paragraphs with sentences and offsets.

    Blocks from extract are already in reading order; each non-empty block becomes
    one paragraph, carrying its own ``page_no``/``bbox`` so downstream code never
    has to assume a 1:1 index alignment with the raw block list. Paragraph char
    offsets index into the concatenated document text (blocks joined by a space).
    """
    paragraphs: list[ParagraphSpan] = []
    doc_offset = 0
    for block in blocks:
        text = block.text if hasattr(block, "text") else str(block)
        text = text.strip()
        if not text:
            continue
        if doc_offset > 0:
            doc_offset += 1  # account for the joining space
        start = doc_offset
        end = start + len(text)
        sentences = split_sentences(text)
        paragraphs.append(
            ParagraphSpan(
                text=text,
                char_start=start,
                char_end=end,
                sentences=sentences,
                page_no=getattr(block, "page_no", 1),
                bbox=getattr(block, "bbox", None),
                page_width=getattr(block, "page_width", 0.0) or 0.0,
                page_height=getattr(block, "page_height", 0.0) or 0.0,
                parts=list(getattr(block, "parts", None) or []),
            )
        )
        doc_offset = end
    return paragraphs
