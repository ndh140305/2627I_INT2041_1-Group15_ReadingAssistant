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
