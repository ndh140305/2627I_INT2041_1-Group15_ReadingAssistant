from __future__ import annotations

import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

import fitz  # PyMuPDF

# Minimum width (px) of a text-free centre band to call it a column gutter.
GUTTER_MIN_PX = 6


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
        raise PdfValidationError("PDF ﾄ柁ｰ盻｣c mﾃ｣ hoﾃ｡ (encrypted)")
    return doc


def inspect_pdf(path: str | Path) -> dict:
    """Synchronous validation used at upload (D-07): returns metadata or raises."""
    with _open_readable(path) as doc:
        num_pages = doc.page_count
        if num_pages == 0:
            raise PdfValidationError("PDF khﾃｴng cﾃｳ trang nﾃo")
        page_chars = [len(doc[i].get_text("text")) for i in range(min(num_pages, 3))]
        # A real text layer means at least one of the sampled pages has a
        # meaningful amount of extractable text. Scans/images extract ~0.
        if not any(n >= MIN_TEXT_CHARS_PER_PAGE for n in page_chars):
            raise PdfValidationError("PDF khﾃｴng cﾃｳ l盻孅 vﾄハ b蘯｣n (cﾃｳ th盻・lﾃ b蘯｣n scan)")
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

    def bbox(self) -> tuple[float, float, float, float]:
        return (round(self.x0, 2), round(self.y0, 2), round(self.x1, 2), round(self.y1, 2))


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


def _page_gap(words: list[tuple], width: float) -> tuple[int, float] | None:
    """Largest text-free run of word centres in the middle of the page.

    Uses word *centres* (not boxes): a legitimately single-column page has words
    spanning the whole width, so its only runs are a few pixels wide. A real
    two-column gutter is consistently wider (measured 18窶・2 px on CVPR/ACL PDFs)
    and sits near the middle of the text block.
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
            first = current[0]
            blocks.append(
                TextBlock(
                    text=merged,
                    page_no=0,  # filled by caller
                    bbox=first.bbox(),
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
    """Extract paragraphs per page with column-aware reading order.

    Two-column detection is decided per *document*, not per page: pages of the
    same paper share a layout, while individual pages may be figures, tables or
    full-width paragraphs that hide the gutter locally.
    """
    with _open_readable(path) as doc:
        num_pages = doc.page_count
        if num_pages > max_pages:
            raise PdfValidationError(f"PDF vﾆｰ盻｣t quﾃ｡ {max_pages} trang")

        pages = []
        text_pages = 0
        gaps: list[tuple[float, float]] = []  # (position, page width)
        for page_index in range(num_pages):
            page = doc[page_index]
            width = page.rect.width or 1.0
            page_height = page.rect.height or 1.0
            lines, words = _page_lines(page)
            pages.append((lines, words, width, page_height))
            if words:
                text_pages += 1
                gap = _page_gap(words, width)
                if gap is not None:
                    gaps.append((gap[1], width))

        if not text_pages:
            raise PdfValidationError("PDF khﾃｴng cﾃｳ l盻孅 vﾄハ b蘯｣n (cﾃｳ th盻・lﾃ b蘯｣n scan)")

        # A multi-column document has its gutter on nearly every page and always at
        # the same relative x. Wikipedia-style print layouts produce sporadic centre
        # gaps (infoboxes/tables) at scattered positions, which must not count.
        doc_gutter = None
        if len(gaps) >= 0.6 * text_pages:
            ratios = sorted(position / width for position, width in gaps)
            median_ratio = ratios[len(ratios) // 2]
            consistent = sum(1 for r in ratios if abs(r - median_ratio) <= 0.03) / len(ratios)
            if consistent >= 0.8:
                doc_gutter = median_ratio * (sum(w for _, w in gaps) / len(gaps))

        all_blocks: list[TextBlock] = []
        any_text = False
        for page_index, (lines, words, width, page_height) in enumerate(pages):
            if words:
                any_text = True
            _assign_layout(lines, doc_gutter)
            heights = sorted(line.y1 - line.y0 for line in lines) or [10.0]
            median_height = heights[len(heights) // 2] or 10.0
            for block in _merge_lines(lines, median_height):
                block.page_no = page_index + 1
                block.page_width = width
                block.page_height = page_height
                all_blocks.append(block)

        if not any_text or not any(block.text for block in all_blocks):
            raise PdfValidationError("PDF khﾃｴng cﾃｳ l盻孅 vﾄハ b蘯｣n (cﾃｳ th盻・lﾃ b蘯｣n scan)")

        return ExtractedDocument(
            num_pages=num_pages, is_single_column=doc_gutter is None, blocks=all_blocks
        )
