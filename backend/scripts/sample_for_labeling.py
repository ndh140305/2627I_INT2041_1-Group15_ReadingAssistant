"""Sample paragraphs for human difficulty labelling (B8.1).

Does NOT assign any difficulty label: it only picks paragraphs, shuffles them,
fixes the train/test split by document (D-30) and writes a blank sheet that two
annotators fill in independently (see data/labels/HUONG_DAN_GAN_NHAN.md).

Sources:
  * ``*.pdf``  - segmented with the same extractor/segmenter as ingest, so
                 ``docNN:pNNN`` is the ingest/eval_f1 paragraph ordinal;
  * ``*.txt``  - already reflowed web text (VOA, B8.0/D-31), one paragraph per
                 block separated by blank lines.
The tier of a document is the letters of its id (``doc03`` -> ``doc``,
``voa12`` -> ``voa``); quotas are given per tier because the difficulty level is
unknown until humans label it (D-17: ~133 paragraphs per level).

Non-prose paragraphs (tables, formulas, references, captions) are left out with
``difficulty.is_prose``.

Usage (from backend/):
    python scripts/sample_for_labeling.py ../data/raw ../data/raw_easy \\
        --quota doc=133 --quota voa=267 --out ../data/labels/_sample
Outputs in --out:
    sheet_blank.csv      paragraph_id,label,annotator,notes,text (shuffled; give
                         one copy to each annotator, saved as labels_<name>.csv)
    sample_manifest.csv  paragraph_id,document,tier,split,text (kept by the
                         organiser; annotators do not see tier/split)
"""

from __future__ import annotations

import argparse
import csv
import math
import random
import re
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

_DOC_ID = re.compile(r"^([A-Za-z]+\d+)")
_TIER = re.compile(r"^([A-Za-z]+)")
_BLANK_LINES = re.compile(r"\n\s*\n")


@dataclass
class SourceDoc:
    doc_id: str
    tier: str
    paragraphs: list[tuple[int, str]]  # (ordinal, text)


@dataclass
class SampleRow:
    paragraph_id: str
    doc_id: str
    tier: str
    text: str


def doc_id_from_stem(stem: str) -> str:
    """``doc03_arxiv_2611.05355`` -> ``doc03`` (B0.5 id ``docNN``)."""
    match = _DOC_ID.match(stem)
    if not match:
        raise ValueError(f"file name must start with an id such as doc03 or voa12: {stem}")
    return match.group(1).lower()


def tier_of(doc_id: str) -> str:
    return _TIER.match(doc_id).group(1)


def paragraph_id(doc_id: str, ordinal: int) -> str:
    return f"{doc_id}:p{ordinal:03d}"


def paragraphs_from_pdf(path: Path) -> list[tuple[int, str]]:
    from app.services.extract import extract_document
    from app.services.segment import segment_blocks

    spans = segment_blocks(extract_document(path, max_pages=400).blocks)
    return [(i, span.text) for i, span in enumerate(spans)]


def paragraphs_from_text(path: Path) -> list[tuple[int, str]]:
    raw = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    blocks = [" ".join(block.split()) for block in _BLANK_LINES.split(raw)]
    return list(enumerate(block for block in blocks if block))


def load_sources(directories: list[Path]) -> list[SourceDoc]:
    from app.services.difficulty import is_prose

    docs: list[SourceDoc] = []
    for directory in directories:
        for path in sorted(directory.iterdir()):
            if path.suffix.lower() == ".pdf":
                paragraphs = paragraphs_from_pdf(path)
            elif path.suffix.lower() == ".txt":
                paragraphs = paragraphs_from_text(path)
            else:
                continue
            doc_id = doc_id_from_stem(path.stem)
            prose = [(i, text) for i, text in paragraphs if is_prose(text)]
            docs.append(SourceDoc(doc_id=doc_id, tier=tier_of(doc_id), paragraphs=prose))
    ids = [d.doc_id for d in docs]
    duplicates = {i for i in ids if ids.count(i) > 1}
    if duplicates:
        raise ValueError(f"duplicate document ids: {sorted(duplicates)}")
    return docs


def sample(docs: list[SourceDoc], quotas: dict[str, int], *, seed: int) -> list[SampleRow]:
    """Pick ``quotas[tier]`` paragraphs per tier, spread evenly over its documents.

    Round-robin over the documents of a tier (each in a random paragraph order),
    so no single long paper dominates a tier. The result is shuffled so the
    annotators never read paragraphs in source or tier order.
    """
    rng = random.Random(seed)
    by_tier: dict[str, list[SourceDoc]] = defaultdict(list)
    for doc in docs:
        by_tier[doc.tier].append(doc)

    rows: list[SampleRow] = []
    for tier in sorted(quotas):
        pools = []
        for doc in sorted(by_tier.get(tier, []), key=lambda d: d.doc_id):
            pool = list(doc.paragraphs)
            rng.shuffle(pool)
            pools.append((doc, pool))
        taken = 0
        while taken < quotas[tier] and any(pool for _, pool in pools):
            for doc, pool in pools:
                if taken >= quotas[tier]:
                    break
                if pool:
                    ordinal, text = pool.pop()
                    rows.append(
                        SampleRow(paragraph_id(doc.doc_id, ordinal), doc.doc_id, tier, text)
                    )
                    taken += 1
    rng.shuffle(rows)
    return rows


def assign_split(docs: list[SourceDoc], *, test_share: float, seed: int) -> dict[str, str]:
    """Whole documents go to train or test (D-30), about ``test_share`` per tier.

    Each tier with at least two documents puts at least one in test, so the test
    set covers every source; whether it covers every *label* is only known after
    labelling (label_agreement.py checks it).
    """
    rng = random.Random(seed)
    by_tier: dict[str, list[str]] = defaultdict(list)
    for doc in docs:
        by_tier[doc.tier].append(doc.doc_id)
    split: dict[str, str] = {}
    for tier in sorted(by_tier):
        ids = sorted(by_tier[tier])
        rng.shuffle(ids)
        n_test = math.ceil(test_share * len(ids)) if len(ids) >= 2 else 0
        n_test = min(n_test, len(ids) - 1)
        for index, doc_id in enumerate(ids):
            split[doc_id] = "test" if index < n_test else "train"
    return split


def write_outputs(rows: list[SampleRow], split: dict[str, str], out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    with (out / "sheet_blank.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["paragraph_id", "label", "annotator", "notes", "text"])
        for row in rows:
            writer.writerow([row.paragraph_id, "", "", "", row.text])
    with (out / "sample_manifest.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["paragraph_id", "document", "tier", "split", "text"])
        for row in rows:
            writer.writerow([row.paragraph_id, row.doc_id, row.tier, split[row.doc_id], row.text])


def _parse_quota(values: list[str]) -> dict[str, int]:
    quotas: dict[str, int] = {}
    for value in values:
        tier, _, count = value.partition("=")
        if not tier or not count.isdigit():
            raise argparse.ArgumentTypeError(f"--quota must look like doc=133, got {value!r}")
        quotas[tier.lower()] = int(count)
    return quotas


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("sources", nargs="+", type=Path, help="folders with *.pdf / *.txt")
    parser.add_argument("--quota", action="append", required=True, help="tier=count, repeat")
    parser.add_argument("--test-share", type=float, default=0.2)
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)

    quotas = _parse_quota(args.quota)
    docs = load_sources(args.sources)
    missing = sorted(set(quotas) - {d.tier for d in docs})
    if missing:
        print(f"[sample] no documents for tier(s): {missing}")
        return 1
    rows = sample(docs, quotas, seed=args.seed)
    split = assign_split(docs, test_share=args.test_share, seed=args.seed)
    write_outputs(rows, split, args.out)

    print(f"[sample] {len(rows)} paragraphs from {len(docs)} documents -> {args.out}")
    for tier in sorted(quotas):
        got = sum(1 for r in rows if r.tier == tier)
        available = sum(len(d.paragraphs) for d in docs if d.tier == tier)
        note = "" if got == quotas[tier] else f"  (chỉ có {available} đoạn văn xuôi)"
        test_docs = sorted(d for d, s in split.items() if s == "test" and tier_of(d) == tier)
        print(f"  {tier}: {got}/{quotas[tier]}{note}; test docs: {test_docs}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
