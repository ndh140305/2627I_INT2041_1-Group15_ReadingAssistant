"""Compare two annotators' difficulty labels and build the frozen label file (B8.2).

Never changes or invents a label: disagreements are resolved by the two
annotators in an adjudication file, and ``merge`` refuses to run while any
disagreement is unresolved. See data/labels/HUONG_DAN_GAN_NHAN.md.

Usage (from backend/):
    # pilot (first 20 rows of the shuffled sheet), gate kappa >= 0.5
    python scripts/label_agreement.py kappa ../data/labels/labels_TV2.csv \\
        ../data/labels/labels_TV3.csv --first 20 --min-kappa 0.5
    # full set, gate kappa >= 0.6; writes the rows to adjudicate
    python scripts/label_agreement.py kappa ../data/labels/labels_TV2.csv \\
        ../data/labels/labels_TV3.csv --min-kappa 0.6 \\
        --disagreements ../data/labels/to_adjudicate.csv
    # after the adjudication meeting filled in to_adjudicate.csv
    python scripts/label_agreement.py merge ../data/labels/labels_TV2.csv \\
        ../data/labels/labels_TV3.csv --adjudicated ../data/labels/to_adjudicate.csv \\
        --manifest ../data/labels/_sample/sample_manifest.csv \\
        --out ../data/labels/labels_human.csv

Label values: 1 = dễ, 2 = vừa, 3 = khó (``easy/medium/hard`` accepted). An empty
label means the annotator skipped the paragraph (e.g. notes=khong_phai_van_xuoi).
"""

from __future__ import annotations

import argparse
import csv
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

LEVELS = ["1", "2", "3"]
_ALIASES = {"easy": "1", "medium": "2", "hard": "3", "de": "1", "vua": "2", "kho": "3"}


@dataclass(frozen=True)
class Label:
    label: str | None
    notes: str = ""


@dataclass
class Report:
    n_both: int
    kappa: float | None
    confusion: dict[tuple[str, str], int]
    disagreements: list[str]
    skipped: list[str]
    only_in_one: list[str]
    hard_without_notes: dict[str, list[str]] = field(default_factory=dict)


def normalise_label(value: str | None) -> str | None:
    value = (value or "").strip().lower()
    if not value:
        return None
    value = _ALIASES.get(value, value)
    if value not in LEVELS:
        raise ValueError(f"label must be 1, 2 or 3 (or easy/medium/hard), got {value!r}")
    return value


def read_labels(path: Path) -> dict[str, Label]:
    labels: dict[str, Label] = {}
    with path.open(encoding="utf-8-sig", newline="") as handle:
        for line, row in enumerate(csv.DictReader(handle), start=2):
            pid = (row.get("paragraph_id") or "").strip()
            if not pid:
                continue
            if pid in labels:
                raise ValueError(f"{path}:{line}: duplicate paragraph_id {pid}")
            try:
                label = normalise_label(row.get("label"))
            except ValueError as exc:
                raise ValueError(f"{path}:{line}: {exc}") from None
            labels[pid] = Label(label=label, notes=(row.get("notes") or "").strip())
    return labels


def cohen_kappa(a: list[str], b: list[str]) -> float:
    """Unweighted Cohen's kappa for two equal-length label lists."""
    if len(a) != len(b) or not a:
        raise ValueError("need two non-empty label lists of equal length")
    n = len(a)
    observed = sum(x == y for x, y in zip(a, b, strict=True)) / n
    count_a, count_b = Counter(a), Counter(b)
    expected = sum(count_a[k] * count_b[k] for k in set(a) | set(b)) / (n * n)
    if expected == 1.0:
        return 1.0
    return (observed - expected) / (1.0 - expected)


def compare(a: dict[str, Label], b: dict[str, Label], ids: list[str] | None = None) -> Report:
    ids = ids if ids is not None else sorted(set(a) | set(b))
    pairs: list[tuple[str, str, str]] = []
    skipped: list[str] = []
    only_in_one: list[str] = []
    for pid in ids:
        if pid not in a or pid not in b:
            only_in_one.append(pid)
            continue
        if a[pid].label is None or b[pid].label is None:
            skipped.append(pid)
            continue
        pairs.append((pid, a[pid].label, b[pid].label))
    confusion = Counter((x, y) for _, x, y in pairs)
    kappa = cohen_kappa([x for _, x, _ in pairs], [y for _, _, y in pairs]) if pairs else None

    def hard_missing(labels: dict[str, Label]) -> list[str]:
        return [
            pid
            for pid in ids
            if pid in labels and labels[pid].label == "3" and not labels[pid].notes
        ]

    return Report(
        n_both=len(pairs),
        kappa=kappa,
        confusion=dict(confusion),
        disagreements=[pid for pid, x, y in pairs if x != y],
        skipped=skipped,
        only_in_one=only_in_one,
        hard_without_notes={"A": hard_missing(a), "B": hard_missing(b)},
    )


def merge(
    a: dict[str, Label], b: dict[str, Label], adjudicated: dict[str, Label]
) -> dict[str, Label]:
    """Agreed labels as they are; every disagreement must come from ``adjudicated``."""
    report = compare(a, b)

    def resolved(pid: str) -> bool:
        # an adjudication row needs a label, or notes saying why the paragraph is dropped
        entry = adjudicated.get(pid)
        return entry is not None and (entry.label is not None or bool(entry.notes))

    unresolved = [
        pid
        for pid in report.disagreements + report.skipped + report.only_in_one
        if not resolved(pid)
    ]
    if unresolved:
        raise ValueError(f"{len(unresolved)} paragraph(s) need adjudication: {unresolved[:20]}")
    merged: dict[str, Label] = {}
    for pid in sorted(set(a) | set(b)):
        if pid in adjudicated:
            merged[pid] = adjudicated[pid]
        else:
            notes = a[pid].notes or b[pid].notes
            merged[pid] = Label(a[pid].label, notes)
    return {pid: lab for pid, lab in merged.items() if lab.label is not None}


def split_level_counts(
    merged: dict[str, Label], split: dict[str, str]
) -> tuple[dict[str, dict[str, int]], list[str]]:
    counts: dict[str, dict[str, int]] = {}
    for pid, lab in merged.items():
        part = split.get(pid, "?")
        counts.setdefault(part, {level: 0 for level in LEVELS})[lab.label] += 1
    warnings = [
        f"split {part!r} has no paragraph with label {level}"
        for part, by_level in counts.items()
        for level in LEVELS
        if by_level[level] == 0
    ]
    return counts, warnings


def read_manifest(path: Path) -> dict[str, dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return {row["paragraph_id"]: row for row in csv.DictReader(handle)}


def write_final(merged: dict[str, Label], manifest: dict[str, dict[str, str]], out: Path) -> None:
    missing = sorted(pid for pid in merged if pid not in manifest)
    if missing:
        raise ValueError(f"paragraph ids not in the sample manifest: {missing[:20]}")
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            ["paragraph_id", "label", "annotator", "split", "notes", "document", "text"]
        )
        for pid in sorted(merged):
            info = manifest[pid]
            writer.writerow(
                [
                    pid,
                    merged[pid].label,
                    "adjudicated",
                    info["split"],
                    merged[pid].notes,
                    info.get("document", ""),
                    info.get("text", ""),
                ]
            )


def _print_report(report: Report, name_a: str, name_b: str) -> None:
    print(f"[kappa] paragraphs labelled by both: {report.n_both}")
    if report.kappa is not None:
        print(f"[kappa] Cohen's kappa = {report.kappa:.3f}")
    print(f"[kappa] confusion (rows {name_a}, columns {name_b}):")
    print("        " + "  ".join(f"{level:>4}" for level in LEVELS))
    for x in LEVELS:
        print(f"  {x:>4}  " + "  ".join(f"{report.confusion.get((x, y), 0):>4}" for y in LEVELS))
    print(f"[kappa] disagreements: {len(report.disagreements)}")
    if report.skipped:
        print(f"[kappa] skipped by at least one annotator: {report.skipped}")
    if report.only_in_one:
        print(f"[kappa] present in only one file: {report.only_in_one[:20]}")
    for who, name in (("A", name_a), ("B", name_b)):
        if report.hard_without_notes[who]:
            print(f"[kappa] {name}: label 3 without notes: {report.hard_without_notes[who]}")


def _sheet_order(path: Path) -> list[str]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return [row["paragraph_id"] for row in csv.DictReader(handle) if row.get("paragraph_id")]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)

    k = sub.add_parser("kappa", help="agreement report between two annotators")
    k.add_argument("a", type=Path)
    k.add_argument("b", type=Path)
    k.add_argument("--first", type=int, help="only the first N rows of file A (pilot)")
    k.add_argument("--min-kappa", type=float, help="exit 1 below this kappa")
    k.add_argument("--disagreements", type=Path, help="write rows to adjudicate here")

    m = sub.add_parser("merge", help="build the frozen labels file")
    m.add_argument("a", type=Path)
    m.add_argument("b", type=Path)
    m.add_argument("--adjudicated", type=Path)
    m.add_argument("--manifest", type=Path, required=True)
    m.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)

    a, b = read_labels(args.a), read_labels(args.b)
    if args.command == "kappa":
        ids = _sheet_order(args.a)[: args.first] if args.first else None
        report = compare(a, b, ids)
        _print_report(report, args.a.stem, args.b.stem)
        if args.disagreements:
            todo = report.disagreements + report.skipped + report.only_in_one
            with args.disagreements.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.writer(handle)
                writer.writerow(["paragraph_id", "label_a", "label_b", "label", "notes"])
                for pid in todo:
                    la = a.get(pid, Label(None)).label or ""
                    lb = b.get(pid, Label(None)).label or ""
                    writer.writerow([pid, la, lb, "", ""])
            print(f"[kappa] {len(todo)} rows to adjudicate -> {args.disagreements}")
        if args.min_kappa is not None and (report.kappa is None or report.kappa < args.min_kappa):
            print(f"[kappa] BELOW threshold {args.min_kappa}: review the rubric and relabel")
            return 1
        return 0

    adjudicated = read_labels(args.adjudicated) if args.adjudicated else {}
    try:
        merged = merge(a, b, adjudicated)
    except ValueError as exc:
        print(f"[merge] {exc}")
        return 1
    manifest = read_manifest(args.manifest)
    split = {pid: row["split"] for pid, row in manifest.items()}
    counts, warnings = split_level_counts(merged, split)
    write_final(merged, manifest, args.out)
    print(f"[merge] {len(merged)} labels -> {args.out}")
    for part in sorted(counts):
        print(f"  {part}: " + ", ".join(f"{lv}={counts[part][lv]}" for lv in LEVELS))
    for warning in warnings:
        print(f"[merge] WARNING: {warning}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
