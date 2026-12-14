from __future__ import annotations

import io

import fitz

PROSE = (
    "Reading comprehension depends on many interacting factors. The surface structure of a "
    "sentence, the familiarity of its words, and the density of its ideas all shape how much "
    "effort a reader must invest. Researchers have long debated whether simple formulas can "
    "capture this complexity. Experiments with controlled corpora suggest that human labels "
    "carry information that formulas miss. A practical system therefore combines behavioral "
    "signals with static text features to decide when to offer help."
)


def make_pdf(pages: int = 2, text: str = PROSE, *, encrypted: bool = False) -> bytes:
    doc = fitz.open()
    for index in range(pages):
        page = doc.new_page()
        # Wrapped inside the margins: a single insert_text line runs off the page,
        # leaving a clipped fragment that is not prose (D-36: needs a 10-word sentence).
        page.insert_textbox(fitz.Rect(72, 60, 540, 400), f"Page {index + 1}. {text}", fontsize=11)
    if encrypted:
        data = doc.tobytes(encryption=fitz.PDF_ENCRYPT_AES_256, owner_pw="o", user_pw="u")
    else:
        data = doc.tobytes()
    doc.close()
    return data


def make_scan_pdf() -> bytes:
    """A PDF with no text layer (simulated scan)."""
    doc = fitz.open()
    page = doc.new_page()
    page.draw_rect(fitz.Rect(72, 72, 300, 300), color=(0, 0, 0), fill=(0.5, 0.5, 0.5))
    data = doc.tobytes()
    doc.close()
    return data


class _Upload:
    def __init__(
        self, data: bytes, filename: str = "doc.pdf", content_type: str = "application/pdf"
    ):
        self.data = data
        self.filename = filename
        self.content_type = content_type


def pdf_upload(data: bytes, filename: str = "doc.pdf") -> dict:
    return {"file": (filename, io.BytesIO(data), "application/pdf")}
