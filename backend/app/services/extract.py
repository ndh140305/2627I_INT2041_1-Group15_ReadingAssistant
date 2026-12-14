from __future__ import annotations

import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

import fitz  # PyMuPDF


class PdfValidationError(Exception):
    """Raised when a PDF cannot be ingested (scan, encrypted, too many pages)."""


@dataclass
class TextBlock:
    text: str
    page_no: int
    bbox: tuple[float, float, float, float]
    page_width: float = 0.0
    page_height: float = 0.0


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
            )
        )
    return lines, words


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
            blocks.append(
                TextBlock(
                    text=merged,
                    page_no=0,  # filled by caller
                    bbox=bbox,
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

        all_blocks: list[TextBlock] = []
        any_two_column = False
        any_text = False
        for page_index in range(num_pages):
            page = doc[page_index]
            width = page.rect.width or 1.0
            page_height = page.rect.height or 1.0
            lines, words = _page_lines(page)
            if not words:
                continue
            any_text = True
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
                all_blocks.append(block)

        if not any_text or not any(block.text for block in all_blocks):
            raise PdfValidationError("PDF không có lớp văn bản (có thể là bản scan)")

        return ExtractedDocument(
            num_pages=num_pages, is_single_column=not any_two_column, blocks=all_blocks
        )
