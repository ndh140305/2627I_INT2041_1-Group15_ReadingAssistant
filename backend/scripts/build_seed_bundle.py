"""Build the pre-computed seed bundle used to auto-provision demo documents.

Extraction + difficulty scoring are expensive (~10 s for the encoder) and must not
run for every new user, so they are done once here and stored as JSON next to the
PDFs. ``app/services/seed.py`` then only inserts rows.

    python scripts/build_seed_bundle.py
"""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services.difficulty_model import score_paragraphs  # noqa: E402
from app.services.extract import extract_document  # noqa: E402
from app.services.segment import segment_blocks  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent.parent
SEED_DIR = ROOT / "data" / "seed"

# Sources are deliberately outside the training corpus (arXiv 2611.* + PLOS ONE +
# OneStopEnglish) so nothing the model was calibrated on is used for the demo.
DOCS = [
    {
        "key": "test-1",
        "file": "test-1.pdf",
        "title": "Test 1 — Solar System (Simple English Wikipedia)",
        "source": "https://simple.wikipedia.org/wiki/Solar_System",
        "license": "CC BY-SA 4.0",
        "level_hint": "easy",
    },
    {
        "key": "test-2",
        "file": "test-2.pdf",
        "title": "Test 2 — Photosynthesis (Wikipedia)",
        "source": "https://en.wikipedia.org/wiki/Photosynthesis",
        "license": "CC BY-SA 4.0",
        "level_hint": "medium/hard",
    },
    {
        "key": "test-3",
        "file": "test-3.pdf",
        "title": "Test 3 — Attention Is All You Need (NeurIPS 2017)",
        "source": "https://proceedings.neurips.cc/paper_files/paper/2017/hash/3f5ee243547dee91fbd053c1c4a845aa-Abstract.html",
        "license": "CC BY 4.0 (NeurIPS proceedings)",
        "level_hint": "hard, equations",
    },
    {
        "key": "test-4",
        "file": "test-4.pdf",
        "title": "Test 4 — Deep Residual Learning (CVPR 2016, two-column)",
        "source": "https://openaccess.thecvf.com/content_cvpr_2016/html/He_Deep_Residual_Learning_CVPR_2016_paper.html",
        "license": "IEEE/CVF open access",
        "level_hint": "hard, figures + two columns",
    },
    {
        "key": "test-5",
        "file": "test-5.pdf",
        "title": "Test 5 — BERT (NAACL 2019, two-column, tables)",
        "source": "https://aclanthology.org/N19-1423/",
        "license": "CC BY 4.0 (ACL Anthology)",
        "level_hint": "medium, tables + two columns",
    },
]


def main() -> int:
    bundle_docs = []
    for spec in DOCS:
        path = SEED_DIR / spec["file"]
        if not path.exists():
            print(f"missing {path}", file=sys.stderr)
            return 1
        extracted = extract_document(path, max_pages=100)
        spans = segment_blocks(extracted.blocks)
        scores = score_paragraphs([span.text for span in spans])
        paragraphs = []
        for ordinal, (span, score) in enumerate(zip(spans, scores, strict=False)):
            paragraphs.append(
                {
                    "ordinal": ordinal,
                    "text": span.text,
                    "page_no": span.page_no,
                    "bbox": (
                        {
                            "x0": span.bbox[0],
                            "y0": span.bbox[1],
                            "x1": span.bbox[2],
                            "y1": span.bbox[3],
                            "page_no": span.page_no,
                            "page_width": span.page_width or None,
                            "page_height": span.page_height or None,
                        }
                        if span.bbox
                        else None
                    ),
                    "char_start": span.char_start,
                    "char_end": span.char_end,
                    "is_prose": score["is_prose"],
                    "intrinsic_score": score["intrinsic_score"],
                    "intrinsic_level": score["intrinsic_level"],
                    "intrinsic_confidence": score["intrinsic_confidence"],
                    "model_used": score["model_used"],
                    "sentences": [
                        {"text": s.text, "char_start": s.char_start, "char_end": s.char_end}
                        for s in span.sentences
                    ],
                }
            )
        prose = [p for p in paragraphs if p["is_prose"]]
        print(
            f"{spec['key']}: pages={extracted.num_pages} "
            f"single_col={extracted.is_single_column} "
            f"paragraphs={len(paragraphs)} prose={len(prose)}"
        )
        bundle_docs.append(
            {
                **{k: spec[k] for k in ("key", "title", "source", "license")},
                "file": spec["file"],
                "level_hint": spec["level_hint"],
                "num_pages": extracted.num_pages,
                "is_single_column": extracted.is_single_column,
                "paragraphs": paragraphs,
            }
        )

    bundle = {"version": 1, "generated": date.today().isoformat(), "docs": bundle_docs}
    target = SEED_DIR / "bundle.json"
    target.write_text(json.dumps(bundle, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {target} ({target.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
