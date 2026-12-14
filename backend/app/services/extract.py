from __future__ import annotations

import math
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import fitz  # PyMuPDF

# Minimum width (px) of a text-free centre band to call it a column gutter.
GUTTER_MIN_PX = 6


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
    font_size: float = 0.0  # dominant font size of the block's lines, in points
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
    size: float = 0.0  # dominant font size in points
    bold: bool = False  # nearly all characters set in a bold face


def dominant_size(spans: list[tuple[float, int]]) -> float:
    """Font size carrying the most characters, from ``(size, n_chars)`` pairs.

    Sizes are rounded to 0.1pt; a short superscript or inline symbol in another
    size does not change the size of a body line.
    """
    weights: dict[float, int] = defaultdict(int)
    for size, n_chars in spans:
        weights[round(size, 1)] += n_chars
    if not weights:
        return 0.0
    return max(weights, key=lambda size: (weights[size], size))


# Lines/blocks whose sizes differ by more than this are different kinds of text
# (body 10.9pt vs caption 10.0pt vs figure labels 4-7pt in doc01; body 10pt vs
# footnote 9pt in doc08). Measured jitter inside one paragraph stays well below.
SIZE_TOLERANCE_PT = 0.5
SIZE_TOLERANCE_REL = 0.05


# A line counts as bold when this share of its characters is bold, so one bold
# word inside a body line does not make the line a heading.
BOLD_LINE_SHARE = 0.9
# A bold line this short is a heading ("Abstract", "2 Related Work"), not a
# bold paragraph; it is kept apart from the regular text next to it.
HEADING_MAX_WORDS = 8
_BOLD_FLAG = 16  # PyMuPDF span flag bit 4


def _is_heading_break(a: _Line, b: _Line) -> bool:
    """True when one line is a short bold heading and the other is regular text."""
    if a.bold == b.bold:
        return False
    heading = a if a.bold else b
    return len(heading.text.split()) <= HEADING_MAX_WORDS


def _same_size(a: float, b: float) -> bool:
    if a <= 0 or b <= 0:  # unknown size: do not split on it
        return True
    return abs(a - b) <= max(SIZE_TOLERANCE_PT, SIZE_TOLERANCE_REL * max(a, b))


def _line_sizes(page, textpage) -> dict[tuple[int, int], tuple[float, bool]]:
    """Dominant font size and bold flag per (block, line), keyed like ``get_text("words")``.

    Both views come from the same TextPage, so their block/line numbers match.
    """
    sizes: dict[tuple[int, int], tuple[float, bool]] = {}
    layout = page.get_text("dict", textpage=textpage)
    for block_no, block in enumerate(layout["blocks"]):
        for line_no, line in enumerate(block.get("lines", [])):
            spans = [(span["size"], len(span["text"].strip())) for span in line["spans"]]
            total = sum(n for _, n in spans)
            bold = sum(
                len(span["text"].strip()) for span in line["spans"] if span["flags"] & _BOLD_FLAG
            )
            sizes[(block_no, line_no)] = (
                dominant_size(spans),
                total > 0 and bold >= BOLD_LINE_SHARE * total,
            )
    return sizes


def _page_lines(page) -> tuple[list[_Line], list[tuple]]:
    """Regroup page words into lines.

    PyMuPDF's block segmentation merges the two columns of a two-column page into
    one wide block, so block geometry cannot be used for layout detection. Words
    carry their own boxes, which we group by (block, line) to recover real lines.
    """
    textpage = page.get_textpage(flags=fitz.TEXTFLAGS_WORDS)
    words = page.get_text("words", textpage=textpage)
    sizes = _line_sizes(page, textpage)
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
                size=sizes.get(key, (0.0, False))[0],
                bold=sizes.get(key, (0.0, False))[1],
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
# "Figure 3:", "Table 2", "Fig. 4" and sub-figure labels such as "(a) Broad reaching"
_CAPTION = re.compile(
    r"^(?:(?:fig(?:ure)?|table|algorithm|listing)\.?\s*[A-Z]?\d+|\([a-z]\)\s)",
    re.IGNORECASE,
)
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


def _skippable(block: TextBlock, body_size: float, *, before_break: bool) -> bool:
    """Text that may sit between the two halves of a cut paragraph."""
    text = block.text
    if before_break and _FOOTNOTE.match(text):
        return True
    return (
        not _same_size(block.font_size, body_size)
        or bool(_CAPTION.match(text))
        or not _looks_like_prose(text, 3)
    )


def _edge_index(blocks: list[TextBlock], body_size: float, *, tail: bool) -> int | None:
    """Index of the block at the break edge that could be (or continue) the cut paragraph.

    Text in another size than the body (figure labels, footnotes) and blocks
    recognised as captions/footnotes are skipped without limit; at most
    ``MAX_SKIPPED_BLOCKS`` other body-size blocks (tables, formulas) are skipped.
    """
    order = range(len(blocks) - 1, -1, -1) if tail else range(len(blocks))
    skipped_body = 0
    for index in order:
        block = blocks[index]
        if not _skippable(block, body_size, before_break=tail):
            return index
        recognised = _CAPTION.match(block.text) or (tail and _FOOTNOTE.match(block.text))
        if _same_size(block.font_size, body_size) and not recognised:
            skipped_body += 1
            if skipped_body > MAX_SKIPPED_BLOCKS:
                return None
    return None


def _continues(before: TextBlock, after: TextBlock) -> bool:
    return (
        not _SENTENCE_END.search(before.text)
        and _looks_like_prose(before.text[-200:], 6)
        and after.text[:1].islower()
        and _same_size(before.font_size, after.font_size)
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
        font_size=first.font_size,
        flow=first.flow,
    )


def _join_continuations(blocks: list[TextBlock]) -> list[TextBlock]:
    """Re-join a paragraph cut by a page or column break.

    Only the edges of consecutive flow segments are considered. The cut paragraph
    must end mid-sentence, the continuation must start in lower case and both
    must be in the same size; footnotes, captions, tables and figure labels at
    the break edge are skipped (see ``_edge_index``).
    """
    segments: list[list[TextBlock]] = []
    for block in blocks:
        if segments and segments[-1][-1].flow == block.flow:
            segments[-1].append(block)
        else:
            segments.append([block])

    body_size = dominant_size([(block.font_size, len(block.text)) for block in blocks])
    previous: list[TextBlock] | None = None
    for segment in segments:
        if previous is not None:
            a_index = _edge_index(previous, body_size, tail=True)
            b_index = _edge_index(segment, body_size, tail=False)
            if (
                a_index is not None
                and b_index is not None
                and _continues(previous[a_index], segment[b_index])
            ):
                previous[a_index] = _merge_blocks(previous[a_index], segment.pop(b_index))
        if segment:
            previous = segment
    return [block for segment in segments for block in segment]


def _count_gaps(covered: list[bool], min_gap: float) -> int:
    """Blank runs at least ``min_gap`` bins wide between the leftmost and rightmost text."""
    if True not in covered:
        return 0
    first = covered.index(True)
    last = len(covered) - 1 - covered[::-1].index(True)
    gaps = 0
    run = 0
    for value in covered[first : last + 1]:
        if value:
            gaps += run >= min_gap
            run = 0
        else:
            run += 1
    return gaps


def _page_gap(words: list[tuple], width: float) -> tuple[int, float] | None:
    """Largest text-free run of word centres in the middle of the page.

    Uses word *centres* (not boxes): a single-column page has words spanning the
    whole width, so its only runs are a few pixels wide. A real two-column gutter
    is consistently wider (measured 18-22 px on CVPR/ACL PDFs) and sits near the
    middle of the text block (D-37).
    """
    if len(words) < 40 or width <= 0:
        return None
    bins = int(round(width))
    covered = [False] * bins
    for word in words:
        centre = min(bins - 1, max(0, int((word[0] + word[2]) / 2)))
        covered[centre] = True

    lo = int(0.25 * bins)
    hi = int(0.75 * bins)
    best = 0
    best_start = 0
    run = 0
    for index in range(lo, hi):
        if not covered[index]:
            run += 1
            if run > best:
                best = run
                best_start = index - run + 1
        else:
            run = 0
    if best < GUTTER_MIN_PX:
        return None
    # A full-page table leaves one blank strip between each pair of its columns
    # (doc08 pages 28, 30, 31); a two-column page has exactly one (B5).
    if _count_gaps(covered, max(GUTTER_MIN_PX, best / 2)) > 1:
        return None
    position = best_start + best / 2
    if not (0.35 * width <= position <= 0.65 * width):
        return None
    # Text must actually exist on both sides, otherwise this is just a page whose
    # body happens to end before the middle (e.g. a short single-column document).
    left = sum(1 for w in words if (w[0] + w[2]) / 2 < position)
    right = sum(1 for w in words if (w[0] + w[2]) / 2 > position)
    if min(left, right) < 0.2 * len(words):
        return None
    return best, position


def _detect_gutter(words: list[tuple], width: float) -> float | None:
    """Return the x-centre of a vertical text-free gutter, or None for single column."""
    gap = _page_gap(words, width)
    return gap[1] if gap is not None else None


def _document_gutter(gaps: list[tuple[float, float]], text_pages: int) -> float | None:
    """Gutter x for the whole document, or None when it is single column (D-37).

    A multi-column document has its gutter on nearly every page and always at the
    same relative x. Wikipedia-style print layouts and full-page tables produce
    sporadic centre gaps at scattered positions, which must not count.
    """
    if not gaps or len(gaps) < 0.6 * text_pages:
        return None
    ratios = sorted(position / width for position, width in gaps)
    median_ratio = ratios[len(ratios) // 2]
    consistent = sum(1 for r in ratios if abs(r - median_ratio) <= 0.03) / len(ratios)
    if consistent < 0.8:
        return None
    return median_ratio * (sum(w for _, w in gaps) / len(gaps))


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


# Lines whose tops differ by less than this share of their height sit on the
# same visual row: a bold run-in heading ("Encoder:") starts a fraction of a
# point lower than the regular text next to it.
SAME_ROW_SHARE = 0.4


def _reading_order(lines: list[_Line]) -> list[_Line]:
    """Band, column, then row top to bottom; within one visual row, left to right."""
    ordered = sorted(
        lines,
        key=lambda line: (line.band, 2 if line.column == -1 else line.column, line.y0, line.x0),
    )
    result: list[_Line] = []
    row: list[_Line] = []
    for line in ordered:
        if row:
            first = row[0]
            same_row = (
                line.band == first.band
                and line.column == first.column
                and line.y0 - first.y0 <= SAME_ROW_SHARE * max(first.y1 - first.y0, 0.1)
            )
            if not same_row:
                result.extend(sorted(row, key=lambda item: item.x0))
                row = []
        row.append(line)
    result.extend(sorted(row, key=lambda item: item.x0))
    return result


def _merge_lines(lines: list[_Line], median_height: float) -> list[TextBlock]:
    """Merge vertically adjacent lines into paragraph blocks."""
    ordered = _reading_order(lines)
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
                    font_size=dominant_size([(ln.size, len(ln.text)) for ln in current]),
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
                # a change of size ends the block: footnote, caption, figure label
                and _same_size(line.size, prev.size)
                # a short bold line in the body size is a heading ("Abstract")
                and not _is_heading_break(prev, line)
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
        kept: list[tuple[int, list[_Line], float, float]] = []
        gaps: list[tuple[float, float]] = []  # (gutter position, page width)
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
            kept.append((page_index, lines, width, page_height))
            gap = _page_gap(words, width)
            if gap is not None:
                gaps.append((gap[1], width))

        # Pass 3: one layout decision for the whole document (D-37).
        doc_gutter = _document_gutter(gaps, len(kept))
        all_blocks: list[TextBlock] = []
        for page_index, lines, width, page_height in kept:
            _assign_layout(lines, doc_gutter)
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
            num_pages=num_pages, is_single_column=doc_gutter is None, blocks=all_blocks
        )
