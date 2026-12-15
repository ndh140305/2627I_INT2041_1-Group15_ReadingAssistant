"""Download SetFit/onestop_english (human-labelled 3-grade corpus) to data/external/.

Uses the HF datasets-server rows API (no auth). Writes data/external/onestop.jsonl
with {text, label(0/1/2), label_text, split}.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent.parent
OUT = ROOT / "data" / "external"
OUT.mkdir(parents=True, exist_ok=True)
DS = "SetFit/onestop_english"
PAGE = 100


def fetch_split(client: httpx.Client, split: str) -> list[dict]:
    rows: list[dict] = []
    offset = 0
    while True:
        r = client.get(
            "https://datasets-server.huggingface.co/rows",
            params={
                "dataset": DS,
                "config": "default",
                "split": split,
                "offset": offset,
                "length": PAGE,
            },
        )
        r.raise_for_status()
        j = r.json()
        batch = j.get("rows", [])
        if not batch:
            break
        for item in batch:
            row = item["row"]
            rows.append(
                {
                    "text": row["text"],
                    "label": int(row["label"]),
                    "label_text": row.get("label_text"),
                    "split": split,
                }
            )
        offset += PAGE
        if offset >= j.get("num_rows_total", offset):
            break
        time.sleep(0.2)
    return rows


def main() -> int:
    with httpx.Client(
        timeout=60, follow_redirects=True, headers={"User-Agent": "corpus-builder"}
    ) as c:
        train = fetch_split(c, "train")
        test = fetch_split(c, "test")
    allrows = train + test
    out = OUT / "onestop.jsonl"
    with out.open("w", encoding="utf-8") as fh:
        for row in allrows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    from collections import Counter

    print(f"[onestop] train={len(train)} test={len(test)} total={len(allrows)} -> {out}")
    print(f"[onestop] label dist: {dict(Counter(r['label'] for r in allrows))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
