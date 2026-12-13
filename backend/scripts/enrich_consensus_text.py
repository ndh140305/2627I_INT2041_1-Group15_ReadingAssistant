"""One-off: attach paragraph text to labels_consensus.csv using labels_llm.csv.

Consensus labels were produced by joining two LLM passes, so they carry only
``paragraph_id``. The first pass (``labels_llm.csv``) has the exact paragraph text
the labeler saw, so joining by ``paragraph_id`` is the most faithful source of
text — better than re-segmenting the PDF (which drifts when the segmenter
changes). Output: ``data/labels/labels_consensus_text.csv``.
"""

from __future__ import annotations

import csv
from pathlib import Path

LABELS = Path(__file__).resolve().parents[2] / "data" / "labels"


def main() -> int:
    source = {}
    with (LABELS / "labels_llm.csv").open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            source[row["paragraph_id"]] = row.get("text", "")

    rows = []
    missing = 0
    with (LABELS / "labels_consensus.csv").open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        fields = reader.fieldnames + ["text"]
        for row in reader:
            text = source.get(row["paragraph_id"], "")
            if not text:
                missing += 1
                continue
            row["text"] = text
            rows.append(row)

    with (LABELS / "labels_consensus_text.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    print(f"wrote {len(rows)} rows ({missing} unresolved) -> labels_consensus_text.csv")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
