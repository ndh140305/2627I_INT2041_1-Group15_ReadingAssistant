"""Join pass-2 positional labels back to paragraph ids, compare with pass 1,
report agreement + Cohen's kappa, and emit the disagreement list for adjudication.

Run: python scripts/join_passes.py
"""

from __future__ import annotations

import csv
import random
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
LABELS = ROOT / "data/labels"
LLM = LABELS / "_llm"
LEVELS = ["easy", "medium", "hard"]


def kappa(a: list[str], b: list[str]) -> float:
    n = len(a)
    if n == 0:
        return 0.0
    po = sum(1 for x, y in zip(a, b, strict=False) if x == y) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[lvl] * cb[lvl] for lvl in LEVELS) / (n * n)
    if pe == 1.0:
        return 1.0
    return (po - pe) / (1 - pe)


def main() -> int:
    rows = list(csv.DictReader((LABELS / "labels_llm.csv").open(encoding="utf-8")))
    ids = [r["paragraph_id"] for r in rows]
    order = list(range(len(rows)))
    random.Random(20261127).shuffle(order)

    p2: dict[str, str] = {}
    for batch in range(8):
        ids_batch = [ids[i] for i in order[batch * 75 : (batch + 1) * 75]]
        labels = (LLM / f"p2_b{batch:02d}.txt").read_text(encoding="utf-8").split()
        if len(labels) != len(ids_batch):
            raise SystemExit(f"batch {batch}: {len(labels)} labels vs {len(ids_batch)} ids")
        for pid, lab in zip(ids_batch, labels, strict=False):
            if lab not in LEVELS:
                raise SystemExit(f"bad label {lab!r} in batch {batch}")
            p2[pid] = lab

    pass1 = {r["paragraph_id"]: r["label"] for r in rows}
    a = [pass1[pid] for pid in ids]
    b = [p2[pid] for pid in ids]

    agree = sum(1 for x, y in zip(a, b, strict=False) if x == y)
    print(f"n={len(a)} agreement={agree}/{len(a)} = {agree/len(a):.3f}")
    print(f"cohen_kappa={kappa(a, b):.3f}")
    print(f"pass1 dist: {dict(Counter(a))}")
    print(f"pass2 dist: {dict(Counter(b))}")
    conf = Counter(zip(a, b, strict=False))
    print("confusion (pass1 -> pass2):")
    for k, v in sorted(conf.items()):
        print(f"  {k[0]:>6} -> {k[1]:<6} {v}")

    dis = [(pid, pass1[pid], p2[pid]) for pid in ids if pass1[pid] != p2[pid]]
    out = LLM / "disagreements.txt"
    with out.open("w", encoding="utf-8") as fh:
        for pid, l1, l2 in dis:
            text = next(r["text"] for r in rows if r["paragraph_id"] == pid)
            fh.write(f"### {pid} | p1={l1} p2={l2}\n{text}\n")
    print(f"disagreements={len(dis)} -> {out.name}")

    with (LABELS / "labels_pass2.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["paragraph_id", "label", "annotator", "split", "notes"])
        for r in rows:
            pid = r["paragraph_id"]
            w.writerow([pid, p2[pid], "llm-pass2", r["split"], ""])
    print("wrote labels_pass2.csv")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
