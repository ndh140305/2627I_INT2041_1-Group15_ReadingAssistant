"""B4: paragraph geometry (bbox) and sentence offsets from extract + segment.

PDFs are generated with PyMuPDF in ``tmp_path`` so the tests need no real corpus
file and no network.
"""

from __future__ import annotations

import fitz
import pytest

from app.services.extract import extract_document
from app.services.segment import segment_blocks

PAGE_W, PAGE_H = 612, 792
FONT = 10
LINE_STEP = 14  # < 1.2 * line height, so the lines merge into one paragraph

# Lines of deliberately different widths: the widest is NOT the first line.
PARAGRAPH_LINES = [
    "Short opening line.",
    "A considerably longer second line that reaches much further right.",
    "Third line of medium length here.",
    "Last line.",
]


def _single_paragraph_pdf(path) -> list[fitz.Rect]:
    """Write one multi-line paragraph; return the true rect of every line."""
    doc = fitz.open()
    page = doc.new_page(width=PAGE_W, height=PAGE_H)
    y = 100
    for line in PARAGRAPH_LINES:
        page.insert_text((72, y), line, fontsize=FONT)
        y += LINE_STEP
    doc.save(path)
    doc.close()

    with fitz.open(path) as reopened:
        words = reopened[0].get_text("words")
    rects: dict[tuple[int, int], fitz.Rect] = {}
    for w in words:
        key = (w[5], w[6])
        rects[key] = rects.get(key, fitz.Rect(w[:4])) | fitz.Rect(w[:4])
    return list(rects.values())


def test_paragraph_bbox_covers_every_line(tmp_path) -> None:
    path = tmp_path / "one_paragraph.pdf"
    line_rects = _single_paragraph_pdf(path)
    expected = fitz.Rect(line_rects[0])
    for rect in line_rects[1:]:
        expected |= rect

    extracted = extract_document(path, max_pages=5)
    assert len(extracted.blocks) == 1, [b.text for b in extracted.blocks]
    x0, y0, x1, y1 = extracted.blocks[0].bbox

    assert x0 == pytest.approx(expected.x0, abs=0.01)
    assert y0 == pytest.approx(expected.y0, abs=0.01)
    assert x1 == pytest.approx(expected.x1, abs=0.01)  # widest line, not the first
    assert y1 == pytest.approx(expected.y1, abs=0.01)  # bottom of the last line


def test_paragraph_bbox_stays_inside_its_column(tmp_path) -> None:
    path = tmp_path / "two_columns.pdf"
    doc = fitz.open()
    page = doc.new_page(width=PAGE_W, height=PAGE_H)
    gutter_x = PAGE_W / 2
    y = 80
    for row in range(12):
        page.insert_text((40, y), f"left column words row {row} alpha beta.", fontsize=9)
        page.insert_text((gutter_x + 20, y), f"right column words row {row} gamma.", fontsize=9)
        y += 12
    doc.save(path)
    doc.close()

    extracted = extract_document(path, max_pages=5)
    assert extracted.is_single_column is False
    for block in extracted.blocks:
        x0, _, x1, _ = block.bbox
        if block.text.startswith("left"):
            assert x1 < gutter_x, block.text
        else:
            assert x0 > gutter_x, block.text


def test_bbox_is_page_coordinates_with_page_size(tmp_path) -> None:
    path = tmp_path / "one_paragraph.pdf"
    _single_paragraph_pdf(path)
    block = extract_document(path, max_pages=5).blocks[0]
    x0, y0, x1, y1 = block.bbox
    assert block.page_no == 1
    assert (block.page_width, block.page_height) == (PAGE_W, PAGE_H)
    assert 0 <= x0 < x1 <= PAGE_W
    assert 0 <= y0 < y1 <= PAGE_H


RUNNING_HEADER = "Journal of Reading Studies - Vol. 3 (2026)"
BODY = "Body paragraph text on page {n} explains the method in plain words."
# Distinct wording per page. Lines that differ only in their digits share a
# signature and count as repeated (that is how "Page 3"-style headers match).
LOW_LINES = [
    "takes little time on a laptop, well below the control period.",
    "experts usually tune these gains by hand for each robot arm.",
    "we release the code and data so others can repeat the study.",
]


def _paged_pdf(
    path,
    pages: int,
    *,
    header: bool = True,
    page_numbers: str | None = "{n}",
    unique_low_line: bool = False,
    watermark: bool = False,
    two_columns: bool = False,
) -> None:
    doc = fitz.open()
    for n in range(1, pages + 1):
        page = doc.new_page(width=PAGE_W, height=PAGE_H)
        if header:
            page.insert_text((72, 40), RUNNING_HEADER, fontsize=9)
        if two_columns:
            y = 120
            for row in range(12):
                page.insert_text((40, y), f"left words row {row} page {n} alpha.", fontsize=9)
                page.insert_text((PAGE_W / 2 + 20, y), f"right words row {row} beta.", fontsize=9)
                y += 12
        else:
            page.insert_text((72, 300), BODY.format(n=n), fontsize=FONT)
        if unique_low_line:
            # Real body text that happens to sit inside the bottom 10% band (see doc02).
            page.insert_text((72, 0.92 * PAGE_H), LOW_LINES[n - 1])
        if page_numbers is not None:
            page.insert_text((PAGE_W / 2, 0.96 * PAGE_H), page_numbers.format(n=n, total=pages))
        if watermark and n == 1:
            page.insert_text((20, 500), "arXiv:2611.00001v1 [cs.CL] 3 Nov 2026", rotate=90)
    doc.save(path)
    doc.close()


def _texts(path) -> list[str]:
    return [block.text for block in extract_document(path, max_pages=50).blocks]


def test_running_header_and_page_numbers_are_dropped(tmp_path) -> None:
    path = tmp_path / "paged.pdf"
    _paged_pdf(path, pages=4)
    texts = _texts(path)
    assert texts == [BODY.format(n=n) for n in range(1, 5)]


def test_page_x_of_y_footer_is_dropped(tmp_path) -> None:
    path = tmp_path / "page_of.pdf"
    _paged_pdf(path, pages=3, header=False, page_numbers="Page {n} of {total}")
    assert _texts(path) == [BODY.format(n=n) for n in range(1, 4)]


def test_non_repeating_body_line_in_margin_is_kept(tmp_path) -> None:
    path = tmp_path / "low_line.pdf"
    _paged_pdf(path, pages=3, unique_low_line=True)
    texts = _texts(path)
    for low_line in LOW_LINES:
        assert low_line in texts
    assert RUNNING_HEADER not in " ".join(texts)


def test_body_at_one_inch_margin_is_kept_even_if_repeated(tmp_path) -> None:
    """Body text set at the usual 72pt top margin is not header furniture."""
    path = tmp_path / "one_inch.pdf"
    doc = fitz.open()
    for _ in range(3):
        page = doc.new_page()  # A4, 842pt tall
        page.insert_text((72, 72), "Identical opening sentence of the body text.", fontsize=11)
    doc.save(path)
    doc.close()
    assert _texts(path) == ["Identical opening sentence of the body text."] * 3


def test_single_page_keeps_top_title_but_drops_page_number(tmp_path) -> None:
    path = tmp_path / "single.pdf"
    _paged_pdf(path, pages=1)
    # A lone top line cannot be told apart from a title, so it stays.
    assert _texts(path) == [RUNNING_HEADER, BODY.format(n=1)]


def test_rotated_side_watermark_is_dropped(tmp_path) -> None:
    path = tmp_path / "watermark.pdf"
    _paged_pdf(path, pages=2, watermark=True)
    texts = _texts(path)
    assert not any("arXiv" in text for text in texts)
    assert texts == [BODY.format(n=n) for n in range(1, 3)]


def test_full_width_header_does_not_hide_two_column_layout(tmp_path) -> None:
    path = tmp_path / "two_col_header.pdf"
    _paged_pdf(path, pages=3, two_columns=True)
    extracted = extract_document(path, max_pages=10)
    assert extracted.is_single_column is False
    texts = [block.text for block in extracted.blocks]
    assert RUNNING_HEADER not in " ".join(texts)
    first_page = [b.text for b in extracted.blocks if b.page_no == 1]
    assert first_page[0].startswith("left") and first_page[-1].startswith("right")


def test_sentence_offsets_slice_paragraph_text(tmp_path) -> None:
    path = tmp_path / "sentences.pdf"
    doc = fitz.open()
    page = doc.new_page(width=PAGE_W, height=PAGE_H)
    lines = [
        "Readers slow down on dense text. Long words add effort, e.g. in",
        "technical prose. The model by J. Smith was tested again. It held",
        "up well across the sample.",
    ]
    y = 100
    for line in lines:
        page.insert_text((72, y), line, fontsize=FONT)
        y += LINE_STEP
    doc.save(path)
    doc.close()

    paragraphs = segment_blocks(extract_document(path, max_pages=5).blocks)
    assert len(paragraphs) == 1
    paragraph = paragraphs[0]
    assert len(paragraph.sentences) >= 3
    for sentence in paragraph.sentences:
        assert paragraph.text[sentence.char_start : sentence.char_end] == sentence.text
    starts = [s.char_start for s in paragraph.sentences]
    assert starts == sorted(starts)
