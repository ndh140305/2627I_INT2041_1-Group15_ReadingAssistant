"""B5: two-column layout detection + reading order (5 sample documents).

Each sample is a real PDF built with PyMuPDF. Text is placed on the page in
physical order, interleaving left and right for every row, so a naive
top-to-bottom sort would interleave the columns. Extraction must instead emit
all left-column blocks before the right-column blocks.
"""

from __future__ import annotations

import fitz
import pytest

from app.services.extract import extract_document

# Short lines that fit inside a ~250pt column so a real gutter exists.
LEFT = [
    [
        "LEFT one alpha beta gamma.",
        "delta epsilon zeta eta theta.",
        "iota kappa lambda mu nu.",
        "xi omicron pi rho sigma.",
    ],
    [
        "LEFT two tau upsilon phi.",
        "chi psi omega alpha beta.",
        "gamma delta epsilon zeta.",
        "eta theta iota kappa.",
    ],
    [
        "LEFT three lambda mu nu.",
        "xi omicron pi rho sigma.",
        "tau upsilon phi chi psi.",
        "omega alpha beta gamma.",
    ],
    [
        "LEFT four delta epsilon.",
        "zeta eta theta iota kappa.",
        "lambda mu nu xi omicron.",
        "pi rho sigma tau upsilon.",
    ],
]
RIGHT = [
    [
        "RIGHT one results tables.",
        "figures and charts follow.",
        "the data clearly show.",
        "a strong upward trend.",
    ],
    [
        "RIGHT two we discuss the.",
        "limitations of the work.",
        "future studies should.",
        "address these points.",
    ],
    [
        "RIGHT three conclusion.",
        "summarises the main.",
        "contribution of this.",
        "piece of research.",
    ],
    ["RIGHT four references.", "and acknowledgements.", "appear at the very.", "end of the paper."],
]


def _two_column_pdf(path, gutter: float = 40.0) -> None:
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    left_x = 40
    right_x = 612 / 2 + gutter / 2
    y = 60
    for row in range(4):
        for col in range(4):
            page.insert_text((left_x, y), LEFT[row][col], fontsize=9)
            page.insert_text((right_x, y), RIGHT[row][col], fontsize=9)
            y += 18
    doc.save(path)
    doc.close()


@pytest.fixture(params=range(5))
def two_column_file(tmp_path, request):
    path = tmp_path / f"two_column_{request.param}.pdf"
    _two_column_pdf(path, gutter=30.0 + request.param * 10)
    return path


def test_two_column_extraction_keeps_column_order(two_column_file) -> None:
    extracted = extract_document(two_column_file, max_pages=10)
    assert extracted.is_single_column is False

    texts = [block.text for block in extracted.blocks]
    assert len(texts) == 2  # one merged paragraph per column
    assert texts[0].startswith("LEFT")
    assert texts[1].startswith("RIGHT")
    # full left column text appears in order
    assert "LEFT one" in texts[0] and "LEFT four" in texts[0]
    assert "RIGHT one" in texts[1] and "RIGHT four" in texts[1]


def test_single_column_pdf_not_split() -> None:
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    y = 60
    for index in range(8):
        page.insert_text(
            (40, y), f"Line {index} of a single column paragraph body text.", fontsize=10
        )
        y += 18
    import tempfile
    from pathlib import Path

    path = Path(tempfile.mkdtemp()) / "single.pdf"
    doc.save(path)
    doc.close()

    extracted = extract_document(path, max_pages=10)
    assert extracted.is_single_column is True
    assert len(extracted.blocks) == 1
    assert "Line 0" in extracted.blocks[0].text and "Line 7" in extracted.blocks[0].text


# --- Full-page tables are not a two-column layout -----------------------------
# doc08 (pages 28, 30, 31) holds full-page tables whose blank strip between two
# table columns runs the whole page height, like a gutter. A table has two or
# more such strips; a two-column text page has exactly one.

TABLE_ROWS = [
    ("k1", "Orange was placed on the plate", "Put orange in the oven"),
    ("k2", "Coke can near the sink", "Put coke can on the plate"),
    ("b2", "Pink cup in the middle", "Put pink cup in the sink"),
    ("b3", "Black bowl on the left", "Pour the bowl in the sink"),
]


def _three_column_table_pdf(path) -> None:
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    y = 80
    for repeat in range(6):
        for scene, placement, task in TABLE_ROWS:
            page.insert_text((60, y), f"{scene}{repeat}", fontsize=9)
            page.insert_text((150, y), placement, fontsize=9)
            page.insert_text((360, y), task, fontsize=9)
            y += 16
    doc.save(path)
    doc.close()


def test_full_page_table_is_not_two_columns(tmp_path) -> None:
    path = tmp_path / "table.pdf"
    _three_column_table_pdf(path)
    extracted = extract_document(path, max_pages=5)
    assert extracted.is_single_column is True
    text = " ".join(block.text for block in extracted.blocks)
    # rows stay in row order instead of reading the whole middle column first
    assert text.index("Put orange in the oven") < text.index("Coke can near the sink")


def test_doc08_real_pdf_is_single_column() -> None:
    from pathlib import Path

    path = Path(__file__).resolve().parents[2] / "data/raw/doc08_arxiv_2611.05368.pdf"
    if not path.exists():
        pytest.skip("data/raw/doc08 không có (PDF bị gitignore)")
    assert extract_document(path, max_pages=100).is_single_column is True
