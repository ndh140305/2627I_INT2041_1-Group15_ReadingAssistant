"""B4: paragraph geometry (bbox) and sentence offsets from extract + segment.

PDFs are generated with PyMuPDF in ``tmp_path`` so the tests need no real corpus
file and no network.
"""

from __future__ import annotations

from datetime import datetime

import fitz
import pytest

from app.services.extract import _CAPTION, _FOOTNOTE, dominant_size, extract_document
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


# --- Paragraphs that continue across a page or column break -----------------

PAGE1_TAIL = [
    "The first paragraph opens on page one and explains the setup of the",
    "experiment in a few plain words, and then it keeps going until the",
]
PAGE2_HEAD = [
    "bottom of the page, where it breaks and continues on the next page.",
    "That is the end of the first paragraph here.",
]


def _flow_pdf(path, page1: list[list[str]], page2: list[list[str]], *, page_size=(612, 792)):
    """Each page holds blocks of lines; page 1 blocks are packed to the page bottom."""
    width, height = page_size
    doc = fitz.open()
    for index, blocks in enumerate((page1, page2)):
        page = doc.new_page(width=width, height=height)
        n_lines = sum(len(b) for b in blocks) + 2 * (len(blocks) - 1)
        y = 0.88 * height - n_lines * LINE_STEP if index == 0 else 100
        for block in blocks:
            for line in block:
                page.insert_text((72, y), line, fontsize=FONT)
                y += LINE_STEP
            y += 2 * LINE_STEP
    doc.save(path)
    doc.close()


def test_paragraph_continues_across_page_break(tmp_path) -> None:
    path = tmp_path / "flow.pdf"
    _flow_pdf(path, [PAGE1_TAIL], [PAGE2_HEAD])
    blocks = extract_document(path, max_pages=5).blocks
    assert len(blocks) == 1
    block = blocks[0]
    assert block.text == " ".join(PAGE1_TAIL + PAGE2_HEAD)
    assert block.page_no == 1
    assert [part["page_no"] for part in block.parts] == [1, 2]
    # Top-level bbox stays the first fragment, so existing overlays keep working.
    first = block.parts[0]
    assert block.bbox == (first["x0"], first["y0"], first["x1"], first["y1"])


def test_finished_sentence_does_not_join_next_page(tmp_path) -> None:
    path = tmp_path / "no_flow.pdf"
    _flow_pdf(
        path,
        [["A complete paragraph on page one ends with a full stop here."]],
        [["Another paragraph starts on page two with a capital letter."]],
    )
    blocks = extract_document(path, max_pages=5).blocks
    assert len(blocks) == 2
    assert all(len(block.parts) <= 1 for block in blocks)


def test_capitalised_start_does_not_join_even_without_full_stop(tmp_path) -> None:
    path = tmp_path / "heading.pdf"
    _flow_pdf(
        path,
        [["The list of related methods includes the following kinds"]],
        [["Results of the main study are reported in this section now."]],
    )
    assert len(extract_document(path, max_pages=5).blocks) == 2


def test_hyphenated_word_is_rejoined_across_pages(tmp_path) -> None:
    path = tmp_path / "hyphen.pdf"
    _flow_pdf(
        path,
        [["Demonstrations in this study were collected through human teleopera-"]],
        [["tion and later filtered by two of the authors."]],
    )
    blocks = extract_document(path, max_pages=5).blocks
    assert len(blocks) == 1
    assert "teleoperation and later" in blocks[0].text


def test_caption_at_top_of_next_page_is_skipped(tmp_path) -> None:
    path = tmp_path / "caption.pdf"
    caption = "Figure 3: Accuracy of every model on the held-out test split."
    _flow_pdf(path, [PAGE1_TAIL], [[caption], PAGE2_HEAD])
    texts = [block.text for block in extract_document(path, max_pages=5).blocks]
    assert texts == [" ".join(PAGE1_TAIL + PAGE2_HEAD), caption]


def test_table_at_top_of_next_page_is_not_joined(tmp_path) -> None:
    path = tmp_path / "table.pdf"
    table = "acc 0.91 0.88 0.75 0.66 f1 0.90 0.87 0.70 0.61 (%) (%) n=40"
    _flow_pdf(path, [PAGE1_TAIL], [[table]])
    texts = [block.text for block in extract_document(path, max_pages=5).blocks]
    assert texts == [" ".join(PAGE1_TAIL), table]


def test_footnote_at_bottom_of_page_is_skipped(tmp_path) -> None:
    path = tmp_path / "footnote.pdf"
    # ASCII "*": the built-in Helvetica renders U+2217 as a middle dot.
    footnote = "*Equal contribution. Correspondence to: someone@example.org"
    _flow_pdf(path, [PAGE1_TAIL, [footnote]], [PAGE2_HEAD])
    texts = [block.text for block in extract_document(path, max_pages=5).blocks]
    assert texts == [" ".join(PAGE1_TAIL + PAGE2_HEAD), footnote]


def test_paragraph_continues_from_left_to_right_column(tmp_path) -> None:
    path = tmp_path / "columns_flow.pdf"
    doc = fitz.open()
    page = doc.new_page(width=PAGE_W, height=PAGE_H)
    left = [f"left column sentence part {i} keeps going on and" for i in range(14)]
    right = [f"right column words carry the same paragraph on {i}" for i in range(14)]
    right[-1] = "and the paragraph finally ends right here."
    y = 100
    for left_line, right_line in zip(left, right, strict=True):
        page.insert_text((40, y), left_line, fontsize=8)
        page.insert_text((PAGE_W / 2 + 20, y), right_line, fontsize=8)
        y += 11
    doc.save(path)
    doc.close()

    extracted = extract_document(path, max_pages=5)
    assert extracted.is_single_column is False
    assert len(extracted.blocks) == 1
    block = extracted.blocks[0]
    assert block.text.startswith("left column") and block.text.endswith("ends right here.")
    left_part, right_part = block.parts
    assert left_part["x1"] < PAGE_W / 2 < right_part["x0"]
    assert left_part["page_no"] == right_part["page_no"] == 1


def test_centered_page_number_under_text_is_dropped(tmp_path) -> None:
    """doc06-style page number: below the text but above the margin band."""
    path = tmp_path / "mid_number.pdf"
    doc = fitz.open()
    for n in (1, 2):
        page = doc.new_page(width=PAGE_W, height=PAGE_H)
        page.insert_text((72, 300), BODY.format(n=n), fontsize=FONT)
        page.insert_text((PAGE_W / 2 - 3, 0.80 * PAGE_H), str(n), fontsize=FONT)
    doc.save(path)
    doc.close()
    assert _texts(path) == [BODY.format(n=n) for n in (1, 2)]


def test_segment_and_ingest_carry_bbox_parts(tmp_path) -> None:
    from app.services.ingest import _bbox_dict

    path = tmp_path / "flow.pdf"
    _flow_pdf(path, [PAGE1_TAIL], [PAGE2_HEAD])
    paragraph = segment_blocks(extract_document(path, max_pages=5).blocks)[0]
    bbox = _bbox_dict(paragraph)
    assert bbox["page_no"] == 1
    assert [part["page_no"] for part in bbox["parts"]] == [1, 2]
    for key in ("x0", "y0", "x1", "y1"):
        assert bbox[key] == bbox["parts"][0][key]


def test_single_fragment_bbox_has_no_parts_key(tmp_path) -> None:
    from app.services.ingest import _bbox_dict

    path = tmp_path / "one_paragraph.pdf"
    _single_paragraph_pdf(path)
    paragraph = segment_blocks(extract_document(path, max_pages=5).blocks)[0]
    assert "parts" not in _bbox_dict(paragraph)


@pytest.mark.parametrize(
    "text",
    [
        "∗Corresponding author: tomov2@llnl.gov",  # doc05
        "1Correspondence to: luxihe@princeton.edu, pj20@illinois.edu.",  # doc07
        "†Work done while at the lab.",
    ],
)
def test_footnote_markers_from_real_papers(text) -> None:
    assert _FOOTNOTE.match(text)


@pytest.mark.parametrize("text", ["In 2020 the method", "the 3 models", "A model"])
def test_body_text_is_not_a_footnote(text) -> None:
    assert not _FOOTNOTE.match(text)


# --- Splitting blocks by font size -------------------------------------------


def _stacked_pdf(path, items: list[tuple[str, float]], *, step: float = 12.5) -> None:
    """Lines stacked with a tight, constant gap; only the font size differs."""
    doc = fitz.open()
    page = doc.new_page(width=PAGE_W, height=PAGE_H)
    y = 120
    for text, size in items:
        page.insert_text((72, y), text, fontsize=size)
        y += step
    doc.save(path)
    doc.close()


BODY_LINES = [
    "Body text of the paper runs in the normal size and reads like prose,",
    "carrying on for a few lines so that it forms a proper paragraph.",
]


def test_footnote_in_smaller_size_is_split_from_body(tmp_path) -> None:
    path = tmp_path / "footnote_size.pdf"
    footnote = "Equal contribution. Correspondence to the first author."
    _stacked_pdf(path, [(line, 10) for line in BODY_LINES] + [(footnote, 8)])
    assert _texts(path) == [" ".join(BODY_LINES), footnote]


def test_caption_in_smaller_size_is_split_from_body(tmp_path) -> None:
    path = tmp_path / "caption_size.pdf"
    caption = "Figure 2: The task and the dataset in numbers."
    _stacked_pdf(path, [(caption, 9)] + [(line, 10.9) for line in BODY_LINES])
    assert _texts(path) == [caption, " ".join(BODY_LINES)]


def test_heading_in_larger_size_is_split_from_body(tmp_path) -> None:
    path = tmp_path / "heading_size.pdf"
    _stacked_pdf(path, [("3 Method", 14)] + [(line, 10) for line in BODY_LINES], step=14)
    assert _texts(path) == ["3 Method", " ".join(BODY_LINES)]


def test_small_size_jitter_does_not_split(tmp_path) -> None:
    path = tmp_path / "jitter.pdf"
    _stacked_pdf(path, [(BODY_LINES[0], 10), (BODY_LINES[1], 10.3)])
    assert _texts(path) == [" ".join(BODY_LINES)]


def test_dominant_size_is_weighted_by_characters() -> None:
    # A body line with a short superscript keeps the body size.
    assert dominant_size([(10.0, 60), (6.0, 2)]) == 10.0
    assert dominant_size([(6.0, 1), (10.0, 3), (10.0, 4)]) == 10.0
    assert dominant_size([]) == 0.0


def test_join_skips_figure_labels_in_small_print(tmp_path) -> None:
    """Small figure text at the top of the next page sits between the halves."""
    path = tmp_path / "figure_labels.pdf"
    doc = fitz.open()
    page = doc.new_page(width=PAGE_W, height=PAGE_H)
    y = 0.88 * PAGE_H - 2 * LINE_STEP
    for line in PAGE1_TAIL:
        page.insert_text((72, y), line, fontsize=FONT)
        y += LINE_STEP
    page = doc.new_page(width=PAGE_W, height=PAGE_H)
    for i, label in enumerate(["prepare three copies", "query key", "brickwall", "readout"]):
        page.insert_text((72 + 110 * i, 90), label, fontsize=5.9)
    y = 160
    for line in PAGE2_HEAD:
        page.insert_text((72, y), line, fontsize=FONT)
        y += LINE_STEP
    doc.save(path)
    doc.close()

    texts = _texts(path)
    assert texts[0] == " ".join(PAGE1_TAIL + PAGE2_HEAD)
    # The labels share one baseline, so PyMuPDF reports them as one line; they
    # stay as their own block after the joined paragraph.
    assert texts[1:] == ["prepare three copies query key brickwall readout"]


def test_join_refuses_continuation_in_other_size(tmp_path) -> None:
    path = tmp_path / "other_size.pdf"
    doc = fitz.open()
    page = doc.new_page(width=PAGE_W, height=PAGE_H)
    y = 0.88 * PAGE_H - 2 * LINE_STEP
    for line in PAGE1_TAIL:
        page.insert_text((72, y), line, fontsize=FONT)
        y += LINE_STEP
    page = doc.new_page(width=PAGE_W, height=PAGE_H)
    small = "lowercase figure annotation text that is not part of the paragraph"
    page.insert_text((72, 100), small, fontsize=6)
    doc.save(path)
    doc.close()
    assert _texts(path) == [" ".join(PAGE1_TAIL), small]


@pytest.mark.parametrize(
    "text",
    [
        "Figure 3: The task.",
        "Fig. 4 shows",
        "Table 2: Task-parameter spaces",
        "(a) Broad full-pose reaching (b) High terminal precision",  # doc02
    ],
)
def test_caption_patterns(text) -> None:
    assert _CAPTION.match(text)


@pytest.mark.parametrize("text", ["(the main result) holds", "tables of results", "a figure"])
def test_body_text_is_not_a_caption(text) -> None:
    assert not _CAPTION.match(text)


# --- Paragraph cap (MAX_PARAGRAPHS) -------------------------------------------
# Figure labels, captions and footnotes are separate blocks now, so a document
# can reach the cap with fragments; the cap must not cut real body text first.


def _span(text: str, start: int = 0):
    from app.services.segment import ParagraphSpan

    return ParagraphSpan(text=text, char_start=start, char_end=start + len(text), sentences=[])


def _prose_if_long(text: str) -> bool:
    return text.startswith("prose")


def test_cap_keeps_everything_under_the_limit() -> None:
    from app.services.ingest import select_paragraphs

    spans = [_span("label"), _span("prose a")]
    kept, dropped = select_paragraphs(spans, 2, is_prose=_prose_if_long)
    assert kept == spans and dropped == 0


def test_cap_drops_non_prose_before_prose_and_keeps_order() -> None:
    from app.services.ingest import select_paragraphs

    texts = ["label 1", "prose a", "label 2", "label 3", "prose b", "label 4", "prose c"]
    kept, dropped = select_paragraphs([_span(t) for t in texts], 5, is_prose=_prose_if_long)
    # all prose kept; the free slots go to the earliest non-prose blocks
    assert [s.text for s in kept] == ["label 1", "prose a", "label 2", "prose b", "prose c"]
    assert dropped == 2


def test_cap_with_more_prose_than_limit_keeps_first_prose_only() -> None:
    from app.services.ingest import select_paragraphs

    texts = ["label", "prose a", "prose b", "prose c"]
    kept, dropped = select_paragraphs([_span(t) for t in texts], 2, is_prose=_prose_if_long)
    assert [s.text for s in kept] == ["prose a", "prose b"]
    assert dropped == 2


def _labels_then_prose_pdf() -> bytes:
    from tests.helpers import PROSE

    doc = fitz.open()
    page = doc.new_page(width=PAGE_W, height=PAGE_H)
    for index, y in enumerate((100, 140, 180, 220)):  # small figure labels, own blocks
        page.insert_text((72, y), f"panel {index}", fontsize=6)
    page.insert_textbox(fitz.Rect(72, 300, 520, 600), PROSE, fontsize=10)
    page = doc.new_page(width=PAGE_W, height=PAGE_H)
    page.insert_textbox(fitz.Rect(72, 100, 520, 400), PROSE, fontsize=10)
    data = doc.tobytes()
    doc.close()
    return data


def test_ingest_cap_keeps_prose_and_records_warning(client, db, monkeypatch) -> None:
    from tests.conftest import auth_headers, register
    from tests.helpers import pdf_upload

    from app.config import settings
    from app.models import IngestJob
    from app.services.ingest import run_ingest

    monkeypatch.setattr(settings, "max_paragraphs", 2)
    token = register(client, "cap@example.com")["access_token"]
    body = client.post(
        "/api/documents",
        headers=auth_headers(token),
        files=pdf_upload(_labels_then_prose_pdf()),
        data={"title": "cap"},
    ).json()
    run_ingest(body["job_id"])

    items = client.get(
        f"/api/documents/{body['document_id']}/paragraphs", headers=auth_headers(token)
    ).json()["items"]
    assert len(items) == 2
    assert all("panel" not in item["text"] for item in items)
    assert [item["ordinal"] for item in items] == [0, 1]
    db.expire_all()
    job = db.get(IngestJob, body["job_id"])
    assert job.status.value == "ready"
    assert "4" in (job.error or "")  # number of dropped blocks is reported


# --- Job lifecycle (B7): retry, claim, reaper, delete during ingest -----------


def _uploaded(client, email: str):
    """Upload a small PDF; TestClient runs the background ingest before returning."""
    from tests.conftest import auth_headers, register
    from tests.helpers import make_pdf, pdf_upload

    token = register(client, email)["access_token"]
    body = client.post(
        "/api/documents",
        headers=auth_headers(token),
        files=pdf_upload(make_pdf(pages=2)),
        data={"title": "lifecycle"},
    ).json()
    return token, body


def _paragraph_rows(db, document_id) -> list:
    from sqlalchemy import select

    from app.models import Paragraph

    db.expire_all()
    return db.scalars(
        select(Paragraph).where(Paragraph.document_id == document_id).order_by(Paragraph.ordinal)
    ).all()


def _requeue(db, job_id) -> None:
    from app.models import IngestJob, JobStatus

    job = db.get(IngestJob, job_id)
    job.status = JobStatus.queued
    db.commit()


def test_rerun_after_requeue_replaces_paragraphs_without_duplicates(client, db) -> None:
    from app.services.ingest import run_ingest

    _, body = _uploaded(client, "rerun@example.com")
    first = [(p.ordinal, p.text) for p in _paragraph_rows(db, body["document_id"])]
    assert first
    _requeue(db, body["job_id"])
    run_ingest(body["job_id"])
    second = [(p.ordinal, p.text) for p in _paragraph_rows(db, body["document_id"])]
    assert second == first


def test_run_ingest_only_claims_a_queued_job(client, db) -> None:
    """A second worker (double retry click, duplicate task) must not run the job again."""
    from app.models import IngestJob, JobStatus
    from app.services.ingest import run_ingest

    _, body = _uploaded(client, "claim@example.com")
    job = db.get(IngestJob, body["job_id"])
    job.status = JobStatus.processing  # someone else owns it
    attempts = job.attempts
    db.commit()
    run_ingest(body["job_id"])
    db.expire_all()
    job = db.get(IngestJob, body["job_id"])
    assert job.status == JobStatus.processing
    assert job.attempts == attempts


def test_failed_rerun_keeps_previous_paragraphs(client, db, monkeypatch) -> None:
    """Old rows are replaced in one transaction, only once the new ones are ready."""
    from app.models import Document, DocumentStatus, IngestJob, JobStatus
    from app.services import ingest

    _, body = _uploaded(client, "keep@example.com")
    before = [p.id for p in _paragraph_rows(db, body["document_id"])]

    def boom(texts):
        raise RuntimeError("scoring crashed")

    monkeypatch.setattr(ingest.difficulty_model, "score_paragraphs", boom)
    _requeue(db, body["job_id"])
    ingest.run_ingest(body["job_id"])

    db.expire_all()
    assert db.get(IngestJob, body["job_id"]).status == JobStatus.failed
    assert db.get(Document, body["document_id"]).status == DocumentStatus.failed
    assert [p.id for p in _paragraph_rows(db, body["document_id"])] == before


def _age_job(db, job_id, minutes: int, *, status, started: bool) -> None:
    from datetime import timedelta

    from app.compat import UTC
    from app.models import IngestJob

    job = db.get(IngestJob, job_id)
    old = datetime.now(UTC) - timedelta(minutes=minutes)
    job.status = status
    job.created_at = old
    job.started_at = old if started else None
    db.commit()


def test_reaper_fails_stale_queued_and_processing_jobs(client, db) -> None:
    from app.models import IngestJob, JobStatus
    from app.services.ingest import reap_stale_jobs

    _, queued = _uploaded(client, "reap1@example.com")
    _, processing = _uploaded(client, "reap2@example.com")
    _age_job(db, queued["job_id"], 120, status=JobStatus.queued, started=False)
    _age_job(db, processing["job_id"], 120, status=JobStatus.processing, started=True)

    assert reap_stale_jobs(db) == 2
    db.expire_all()
    for body in (queued, processing):
        job = db.get(IngestJob, body["job_id"])
        assert job.status == JobStatus.failed
        assert job.error


def test_reaper_keeps_recent_jobs(client, db) -> None:
    from app.models import IngestJob, JobStatus
    from app.services.ingest import reap_stale_jobs

    _, body = _uploaded(client, "reap3@example.com")
    _age_job(db, body["job_id"], 1, status=JobStatus.queued, started=False)
    assert reap_stale_jobs(db) == 0
    db.expire_all()
    assert db.get(IngestJob, body["job_id"]).status == JobStatus.queued


def test_document_deleted_during_ingest_stops_without_error(
    client, db, monkeypatch, caplog
) -> None:
    from app.db import SessionLocal
    from app.models import Document
    from app.services import ingest

    _, body = _uploaded(client, "deleted@example.com")
    real_segment = ingest.segment_blocks

    def delete_then_segment(blocks):
        with SessionLocal() as other:  # the user deletes the document meanwhile
            other.delete(other.get(Document, body["document_id"]))
            other.commit()
        return real_segment(blocks)

    monkeypatch.setattr(ingest, "segment_blocks", delete_then_segment)
    _requeue(db, body["job_id"])
    with caplog.at_level("ERROR"):
        ingest.run_ingest(body["job_id"])
    assert not [r for r in caplog.records if r.levelname == "ERROR"]
    assert _paragraph_rows(db, body["document_id"]) == []


def test_retry_of_ready_document_is_rejected(client, db) -> None:
    """Retry rebuilds paragraphs; on a ready document that would cascade-delete
    the reader's sessions data (quizzes, contents) for nothing."""
    from tests.conftest import auth_headers

    token, body = _uploaded(client, "retryready@example.com")
    response = client.post(
        f"/api/documents/{body['document_id']}/retry", headers=auth_headers(token)
    )
    assert response.status_code == 409
    assert len(_paragraph_rows(db, body["document_id"])) > 0


def test_retry_of_failed_document_runs_again(client, db) -> None:
    from tests.conftest import auth_headers

    from app.models import IngestJob, JobStatus

    token, body = _uploaded(client, "retryfailed@example.com")
    job = db.get(IngestJob, body["job_id"])
    job.status = JobStatus.failed
    db.commit()
    response = client.post(
        f"/api/documents/{body['document_id']}/retry", headers=auth_headers(token)
    )
    assert response.status_code == 200
    db.expire_all()
    job = db.get(IngestJob, body["job_id"])
    assert job.status == JobStatus.ready
    assert job.attempts == 2


def test_concurrent_duplicate_upload_returns_existing_document(client, monkeypatch) -> None:
    """Two identical uploads racing past the dedupe check: the loser hits
    uq_documents_owner_sha256 and must get the winner's document, not a 500."""
    import hashlib
    import uuid as uuid_mod

    from tests.conftest import auth_headers, register
    from tests.helpers import make_pdf, pdf_upload

    from app.api import documents as documents_api
    from app.db import SessionLocal
    from app.models import Document, IngestJob, JobStatus, User

    token = register(client, "race@example.com")["access_token"]
    data = make_pdf(pages=1)
    real_inspect = documents_api.inspect_pdf
    winner: dict = {}

    def racing_inspect(path):
        with SessionLocal() as other:  # the other request commits first
            user = other.query(User).filter_by(email="race@example.com").one()
            document = Document(
                id=uuid_mod.uuid4(),
                owner_id=user.id,
                title="winner",
                sha256=hashlib.sha256(data).hexdigest(),
            )
            other.add(document)
            other.flush()
            other.add(IngestJob(document_id=document.id, user_id=user.id, status=JobStatus.ready))
            other.commit()
            winner["id"] = str(document.id)
        return real_inspect(path)

    monkeypatch.setattr(documents_api, "inspect_pdf", racing_inspect)
    response = client.post(
        "/api/documents",
        headers=auth_headers(token),
        files=pdf_upload(data),
        data={"title": "loser"},
    )
    assert response.status_code in (200, 201)
    body = response.json()
    assert body["deduplicated"] is True
    assert body["document_id"] == winner["id"]


# --- B2: page limit is checked synchronously at upload --------------------------


def _post_pdf(client, token: str, data: bytes):
    from tests.conftest import auth_headers
    from tests.helpers import pdf_upload

    return client.post(
        "/api/documents", headers=auth_headers(token), files=pdf_upload(data), data={"title": "p"}
    )


def _stored_rows(db) -> tuple[int, int]:
    from sqlalchemy import func, select

    from app.models import Document, IngestJob

    db.expire_all()
    return (
        db.scalar(select(func.count(Document.id))),
        db.scalar(select(func.count(IngestJob.id))),
    )


def test_pdf_over_max_pages_is_rejected_without_job(client, db, tmp_path, monkeypatch) -> None:
    from tests.conftest import register
    from tests.helpers import make_pdf

    from app.config import settings

    assert settings.max_pages == 100  # DoD: > 100 pages -> 422
    monkeypatch.setattr(settings, "storage_root", tmp_path / "uploads")
    token = register(client, "toolong@example.com")["access_token"]

    response = _post_pdf(client, token, make_pdf(pages=101))

    assert response.status_code == 422
    assert "100" in response.json()["detail"]
    assert _stored_rows(db) == (0, 0)  # no document, no job
    assert not list((tmp_path / "uploads").rglob("*.pdf"))  # stored file removed


def test_pdf_at_max_pages_is_accepted(client, db, monkeypatch) -> None:
    from tests.conftest import register
    from tests.helpers import make_pdf

    from app.config import settings

    monkeypatch.setattr(settings, "max_pages", 3)
    token = register(client, "limit@example.com")["access_token"]
    assert _post_pdf(client, token, make_pdf(pages=3)).status_code == 201
    assert _post_pdf(client, token, make_pdf(pages=4)).status_code == 422
    assert _stored_rows(db) == (1, 1)


def _heading_pdf(path, heading_bold: bool, inline_bold: bool = False) -> None:
    """A heading line set in the body size, then a body paragraph right below."""
    doc = fitz.open()
    page = doc.new_page(width=PAGE_W, height=PAGE_H)
    page.insert_text(
        (280, 100), "Abstract", fontsize=FONT, fontname="hebo" if heading_bold else "helv"
    )
    y = 100 + LINE_STEP
    for index, line in enumerate(PARAGRAPH_LINES):
        if inline_bold and index == 1:
            # one bold word inside a body line must not split the paragraph
            page.insert_text((72, y), "Bold", fontsize=FONT, fontname="hebo")
            page.insert_text((100, y), line, fontsize=FONT)
        else:
            page.insert_text((72, y), line, fontsize=FONT)
        y += LINE_STEP
    doc.save(path)
    doc.close()


def test_bold_heading_line_in_body_size_is_its_own_block(tmp_path) -> None:
    """Regression (app run, doc04): "Abstract" (bold, body size) was glued to the
    abstract, so the first quiz question read "Abstract Channel _____ ..."."""
    path = tmp_path / "heading.pdf"
    _heading_pdf(path, heading_bold=True)
    texts = [b.text for b in extract_document(path, max_pages=5).blocks]
    assert texts == ["Abstract", " ".join(PARAGRAPH_LINES)]


def test_inline_bold_word_does_not_split_paragraph(tmp_path) -> None:
    path = tmp_path / "inline.pdf"
    _heading_pdf(path, heading_bold=True, inline_bold=True)
    blocks = extract_document(path, max_pages=5).blocks
    assert len(blocks) == 2
    assert blocks[1].text.startswith(PARAGRAPH_LINES[0])


def test_bold_run_in_heading_on_same_row_keeps_paragraph_whole(tmp_path) -> None:
    """Regression (test-3.pdf): a bold run-in heading starts a fraction lower than
    the body text on its row; sorting by y alone put it after the first body line
    and cut the paragraph in two."""
    path = tmp_path / "runin.pdf"
    doc = fitz.open()
    page = doc.new_page(width=PAGE_W, height=PAGE_H)
    page.insert_text((72, 100.4), "Encoder:", fontsize=FONT, fontname="hebo")
    y = 100
    for index, line in enumerate(PARAGRAPH_LINES):
        page.insert_text((130 if index == 0 else 72, y), line, fontsize=FONT)
        y += LINE_STEP
    doc.save(path)
    doc.close()
    texts = [b.text for b in extract_document(path, max_pages=5).blocks]
    assert texts == ["Encoder:", " ".join(PARAGRAPH_LINES)]
