from __future__ import annotations

import math
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import fitz  # PyMuPDF


class PdfValidationError(Exception):
    """Raised when a PDF cannot be ingested (scan, encrypted, too many pages)."""


@dataclass
class TextBlock:
    """One paragraph in reading order.

    ``page_no``/``bbox`` describe the first fragment. A paragraph that continues
    across a page or column break also lists every fragment in ``parts`` (empty
    for a single-fragment paragraph).
    """

    text: str
    page_no: int
    bbox: tuple[float, float, float, float]
    page_width: float = 0.0
    page_height: float = 0.0
    parts: list[dict] = field(default_factory=list)
    # (page_no, band, column): blocks with different flow keys are separated by a
    # page or column break, the only place a paragraph may continue.
    flow: tuple[int, int, int] = (0, 0, 0)


@dataclass
class ExtractedDocument:
    num_pages: int
    is_single_column: bool
    blocks: list[TextBlock] = field(default_factory=list)


def normalize_text(raw: str) -> str:
    """NFKC-normalize, join hyphenated line breaks, collapse whitespace."""
    text = unicodedata.normalize("NFKC", raw)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # join words split across lines with a trailing hyphen: "informa-\ntion" -> "information"
    out_lines: list[str] = []
    for line in text.split("\n"):
        if out_lines and out_lines[-1].endswith("-") and line[:1].islower():
            out_lines[-1] = out_lines[-1][:-1] + line
        else:
            out_lines.append(line)
    text = " ".join(out_lines)
    return " ".join(text.split())


MIN_TEXT_CHARS_PER_PAGE = 100


def _open_readable(path: str | Path):
    """Open a PDF, accepting restriction-only encryption (empty user password).

    A document that only forbids copying/printing still opens with ``authenticate("")``;
    one that requires a real password to open raises.
    """
    doc = fitz.open(path)
    if doc.is_encrypted and not doc.authenticate(""):
        doc.close()
        raise PdfValidationError("PDF được mã hoá (encrypted)")
    return doc


def inspect_pdf(path: str | Path) -> dict:
    """Synchronous validation used at upload (D-07): returns metadata or raises."""
    with _open_readable(path) as doc:
        num_pages = doc.page_count
        if num_pages == 0:
            raise PdfValidationError("PDF không có trang nào")
        page_chars = [len(doc[i].get_text("text")) for i in range(min(num_pages, 3))]
        # A real text layer means at least one of the sampled pages has a
        # meaningful amount of extractable text. Scans/images extract ~0.
        if not any(n >= MIN_TEXT_CHARS_PER_PAGE for n in page_chars):
            raise PdfValidationError("PDF không có lớp văn bản (có thể là bản scan)")
        return {"num_pages": num_pages}


@dataclass
class _Line:
    """One visual line of text, regrouped from PyMuPDF words."""

    text: str
    x0: float
    y0: float
    x1: float
    y1: float
    block: int
    line: int = 0
    column: int = 0
    band: int = 0


def _page_lines(page) -> tuple[list[_Line], list[tuple]]:
    """Regroup page words into lines.

    PyMuPDF's block segmentation merges the two columns of a two-column page into
    one wide block, so block geometry cannot be used for layout detection. Words
    carry their own boxes, which we group by (block, line) to recover real lines.
    """
    words = page.get_text("words")
    groups: dict[tuple[int, int], list[tuple]] = {}
    for word in words:
        groups.setdefault((word[5], word[6]), []).append(word)
    lines: list[_Line] = []
    for key in sorted(groups):
        ws = sorted(groups[key], key=lambda w: w[7])
        text = " ".join(w[4] for w in ws)
        lines.append(
            _Line(
                text=text,
                x0=min(w[0] for w in ws),
                y0=min(w[1] for w in ws),
                x1=max(w[2] for w in ws),
                y1=max(w[3] for w in ws),
                block=key[0],
                line=key[1],
            )
        )
    return lines, words


# Running headers/footers live in the top/bottom margin band. Position alone is not
# enough: real body lines and footnotes also reach into this band (doc02, doc07), so
# a margin line is only dropped when it repeats across pages or is a page number.
# 8% keeps a body line set at the usual 1-inch (72pt) margin out of the band; in the
# corpus, headers sit within the top 5% and footers below 92% of the page height.
MARGIN_FRACTION = 0.08
REPEAT_MIN_PAGES = 2
REPEAT_MIN_SHARE = 0.3
_PAGE_NUMBER = re.compile(
    r"^(?:page\s+)?(?:\d{1,4}|[ivxlcdm]{1,6})(?:\s*(?:of|/)\s*\d{1,4})?$", re.IGNORECASE
)
# Rotated text (arXiv side watermark, rotated axis labels) is never reading text.
ROTATED_ASPECT = 2.0
ROTATED_MIN_CHARS = 12


def _in_margin(line: _Line, page_height: float) -> bool:
    return (
        line.y1 <= MARGIN_FRACTION * page_height or line.y0 >= (1 - MARGIN_FRACTION) * page_height
    )


def _signature(text: str) -> str:
    """Page-independent form of a margin line: case-folded, digits collapsed."""
    return re.sub(r"\d+", "#", " ".join(text.lower().split()))


def _is_rotated(line: _Line) -> bool:
    width = line.x1 - line.x0
    height = line.y1 - line.y0
    chars = len(line.text.replace(" ", ""))
    return chars >= ROTATED_MIN_CHARS and height > ROTATED_ASPECT * max(width, 0.1)


def _repeated_margin_signatures(pages: list[tuple[list[_Line], float]]) -> set[str]:
    """Signatures of margin lines that recur on enough pages to be headers/footers."""
    seen_on: dict[str, set[int]] = defaultdict(set)
    for page_index, (lines, page_height) in enumerate(pages):
        for line in lines:
            if _in_margin(line, page_height):
                seen_on[_signature(line.text)].add(page_index)
    needed = max(REPEAT_MIN_PAGES, math.ceil(REPEAT_MIN_SHARE * len(pages)))
    return {sig for sig, page_set in seen_on.items() if len(page_set) >= needed}


def _is_page_furniture(line: _Line, page_height: float, repeated: set[str]) -> bool:
    if _is_rotated(line):
        return True
    if not _in_margin(line, page_height):
        return False
    text = " ".join(line.text.split())
    return bool(_PAGE_NUMBER.match(text)) or _signature(text) in repeated


PAGE_NUMBER_CENTER_TOLERANCE = 0.10


def _is_bottom_page_number(line: _Line, lines: list[_Line], width: float) -> bool:
    """A page number printed under the text block but above the margin band (doc06)."""
    if not re.fullmatch(r"\d{1,4}", line.text.strip()):
        return False
    centre = (line.x0 + line.x1) / 2
    if abs(centre - width / 2) > PAGE_NUMBER_CENTER_TOLERANCE * width:
        return False
    return all(other is line or other.y1 <= line.y0 for other in lines)


# --- Paragraphs continuing across a page or column break --------------------

_SENTENCE_END = re.compile(r"[.!?:][\"'”’)\]]*$")
_CAPTION = re.compile(r"^(?:fig(?:ure)?|table|algorithm|listing)\.?\s*[A-Z]?\d+", re.IGNORECASE)
_FOOTNOTE = re.compile(r"^(?:[*∗†‡§¶]|\d{1,2}(?=[A-Z]))")
MAX_SKIPPED_BLOCKS = 2


def _looks_like_prose(text: str, min_words: int) -> bool:
    """Cheap prose test for a fragment (tables/formulas are digit/symbol heavy)."""
    sample = text[:200]
    if len(sample.split()) < min_words:
        return False
    letters = sum(ch.isalpha() for ch in sample)
    digits = sum(ch.isdigit() for ch in sample)
    return letters / len(sample) >= 0.65 and digits / len(sample) <= 0.10


def _tail_index(blocks: list[TextBlock]) -> int | None:
    """Last block of a flow segment that could be cut off, skipping footnotes/captions."""
    for skipped, index in enumerate(range(len(blocks) - 1, -1, -1)):
        if skipped > MAX_SKIPPED_BLOCKS:
            break
        text = blocks[index].text
        if _FOOTNOTE.match(text) or _CAPTION.match(text) or not _looks_like_prose(text, 3):
            continue
        return index
    return None


def _head_index(blocks: list[TextBlock]) -> int | None:
    """First block of a flow segment that could continue, skipping captions/tables."""
    for skipped, block in enumerate(blocks):
        if skipped > MAX_SKIPPED_BLOCKS:
            break
        if _CAPTION.match(block.text) or not _looks_like_prose(block.text, 3):
            continue
        return skipped
    return None


def _continues(before: str, after: str) -> bool:
    return (
        not _SENTENCE_END.search(before)
        and _looks_like_prose(before[-200:], 6)
        and after[:1].islower()
    )


def _fragment(block: TextBlock) -> dict:
    x0, y0, x1, y1 = block.bbox
    return {
        "page_no": block.page_no,
        "x0": x0,
        "y0": y0,
        "x1": x1,
        "y1": y1,
        "page_width": block.page_width or None,
        "page_height": block.page_height or None,
    }


def _merge_blocks(first: TextBlock, second: TextBlock) -> TextBlock:
    if first.text.endswith("-"):
        text = first.text[:-1] + second.text
    else:
        text = first.text + " " + second.text
    return TextBlock(
        text=text,
        page_no=first.page_no,
        bbox=first.bbox,
        page_width=first.page_width,
        page_height=first.page_height,
        parts=(first.parts or [_fragment(first)]) + (second.parts or [_fragment(second)]),
        flow=first.flow,
    )


def _join_continuations(blocks: list[TextBlock]) -> list[TextBlock]:
    """Re-join a paragraph cut by a page or column break.

    Only the edges of consecutive flow segments are considered. The cut paragraph
    must end mid-sentence and the continuation must start in lower case; up to
    two footnotes (before the break) and captions/tables (after it) are skipped.
    """
    segments: list[list[TextBlock]] = []
    for block in blocks:
        if segments and segments[-1][-1].flow == block.flow:
            segments[-1].append(block)
        else:
            segments.append([block])

    previous: list[TextBlock] | None = None
    for segment in segments:
        if previous is not None:
            a_index = _tail_index(previous)
            b_index = _head_index(segment)
            if (
                a_index is not None
                and b_index is not None
                and _continues(previous[a_index].text, segment[b_index].text)
            ):
                previous[a_index] = _merge_blocks(previous[a_index], segment.pop(b_index))
        if segment:
            previous = segment
    return [block for segment in segments for block in segment]


def _detect_gutter(words: list[tuple], width: float) -> float | None:
    """Return the x-centre of a vertical text-free gutter, or None for single column.

    A two-column layout leaves a consistent word-free band in the middle of the
    page. We build an x-coverage histogram from the word boxes and look for a
    gap in the central region (30%–70% of the width) that is wide enough to be a
    gutter and has real text on both sides.
    """
    if len(words) < 20 or width <= 0:
        return None
    bins = 240
    covered = [False] * bins
    for word in words:
        first = max(0, int(word[0] / width * bins))
        last = min(bins - 1, int(word[2] / width * bins))
        for index in range(first, last + 1):
            covered[index] = True

    lo = int(0.30 * bins)
    hi = int(0.70 * bins)
    best: tuple[int, int] | None = None
    run_start: int | None = None
    for index in range(lo, hi):
        if not covered[index]:
            if run_start is None:
                run_start = index
        elif run_start is not None:
            if best is None or (index - run_start) > (best[1] - best[0]):
                best = (run_start, index)
            run_start = None
    if run_start is not None and (best is None or (hi - run_start) > (best[1] - best[0])):
        best = (run_start, hi)

    if best is None or (best[1] - best[0]) < bins * 0.012:
        return None
    gutter = (best[0] + best[1]) / 2 / bins * width

    left_words = sum(1 for w in words if w[2] <= gutter)
    right_words = sum(1 for w in words if w[0] >= gutter)
    if left_words < 5 or right_words < 5:
        return None
    return gutter


def _assign_layout(lines: list[_Line], gutter: float | None) -> None:
    """Tag each line with a column and a band; full-width lines split bands."""
    if gutter is None:
        for line in lines:
            line.column = 0
            line.band = 0
        return
    spanning = []
    for line in lines:
        if line.x0 < gutter - 2 and line.x1 > gutter + 2:
            line.column = -1
            spanning.append(line)
        elif line.x1 <= gutter:
            line.column = 0
        else:
            line.column = 1
    for line in lines:
        line.band = sum(1 for span in spanning if span.y0 < line.y0 - 1)


def _merge_lines(lines: list[_Line], median_height: float) -> list[TextBlock]:
    """Merge vertically adjacent lines into paragraph blocks."""
    ordered = sorted(
        lines,
        key=lambda line: (line.band, 2 if line.column == -1 else line.column, line.y0, line.x0),
    )
    blocks: list[TextBlock] = []
    current: list[_Line] = []

    def flush() -> None:
        if not current:
            return
        text = current[0].text
        for nxt in current[1:]:
            if text.endswith("-") and nxt.text[:1].islower():
                text = text[:-1] + nxt.text
            else:
                text = text + " " + nxt.text
        merged = normalize_text(text)
        if merged:
            # The paragraph box is the union of all its lines, not the first line:
            # the Reader overlay (D4) highlights this rectangle on the PDF page.
            bbox = (
                round(min(line.x0 for line in current), 2),
                round(min(line.y0 for line in current), 2),
                round(max(line.x1 for line in current), 2),
                round(max(line.y1 for line in current), 2),
            )
            first = current[0]
            blocks.append(
                TextBlock(
                    text=merged,
                    page_no=0,  # filled by caller
                    bbox=bbox,
                    flow=(0, first.band, first.column),  # page filled by caller
                )
            )
        current.clear()

    for line in ordered:
        if current:
            prev = current[-1]
            contiguous = (
                line.band == prev.band
                and line.column == prev.column
                and (line.y0 - prev.y1) <= 1.2 * median_height
            )
            if not contiguous:
                flush()
        current.append(line)
    flush()
    return blocks


def extract_document(path: str | Path, max_pages: int) -> ExtractedDocument:
    """Extract paragraphs per page with column-aware reading order."""
    with _open_readable(path) as doc:
        num_pages = doc.page_count
        if num_pages > max_pages:
            raise PdfValidationError(f"PDF vượt quá {max_pages} trang")

        # Pass 1: read every page so repeated header/footer lines can be recognised.
        pages: list[tuple[list[_Line], list[tuple], float, float]] = []
        for page_index in range(num_pages):
            page = doc[page_index]
            lines, words = _page_lines(page)
            pages.append((lines, words, page.rect.width or 1.0, page.rect.height or 1.0))
        repeated = _repeated_margin_signatures([(p[0], p[3]) for p in pages])

        # Pass 2: drop page furniture *before* layout detection, so a full-width
        # running header cannot fill the gutter and hide a two-column page.
        all_blocks: list[TextBlock] = []
        any_two_column = False
        any_text = False
        for page_index, (raw_lines, raw_words, width, page_height) in enumerate(pages):
            if not raw_words:
                continue
            any_text = True
            dropped = {
                (line.block, line.line)
                for line in raw_lines
                if _is_page_furniture(line, page_height, repeated)
            }
            lines = [line for line in raw_lines if (line.block, line.line) not in dropped]
            if lines:
                lowest = max(lines, key=lambda line: line.y1)
                if len(lines) > 1 and _is_bottom_page_number(lowest, lines, width):
                    dropped.add((lowest.block, lowest.line))
                    lines.remove(lowest)
            words = [w for w in raw_words if (w[5], w[6]) not in dropped]
            if not lines:
                continue
            gutter = _detect_gutter(words, width)
            if gutter is not None:
                any_two_column = True
            _assign_layout(lines, gutter)
            heights = sorted(line.y1 - line.y0 for line in lines) or [10.0]
            median_height = heights[len(heights) // 2] or 10.0
            for block in _merge_lines(lines, median_height):
                block.page_no = page_index + 1
                block.page_width = width
                block.page_height = page_height
                block.flow = (page_index + 1, *block.flow[1:])
                all_blocks.append(block)

        if not any_text or not any(block.text for block in all_blocks):
            raise PdfValidationError("PDF không có lớp văn bản (có thể là bản scan)")

        all_blocks = _join_continuations(all_blocks)
        return ExtractedDocument(
            num_pages=num_pages, is_single_column=not any_two_column, blocks=all_blocks
        )
