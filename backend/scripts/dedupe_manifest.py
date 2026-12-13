"""Deduplicate data/corpus_manifest.json by file name and drop entries whose PDF is missing."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
RAW = ROOT / "data" / "raw"
MANIFEST = ROOT / "data" / "corpus_manifest.json"


def main() -> int:
    payload = json.loads(MANIFEST.read_text(encoding="utf-8"))
    seen: set[str] = set()
    docs: list[dict] = []
    dropped_missing = 0
    dropped_dup = 0
    for d in payload["documents"]:
        name = d["file"]
        if name in seen:
            dropped_dup += 1
            continue
        if not (RAW / name).exists():
            dropped_missing += 1
            continue
        seen.add(name)
        docs.append(d)

    by_source: dict[str, int] = {}
    for d in docs:
        by_source[d["source"]] = by_source.get(d["source"], 0) + 1

    payload["documents"] = docs
    payload["total"] = len(docs)
    payload["by_source"] = by_source
    payload["deduplicated"] = {"dropped_dup": dropped_dup, "dropped_missing": dropped_missing}
    MANIFEST.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"[dedupe] total={len(docs)} by_source={by_source} "
        f"dropped_dup={dropped_dup} dropped_missing={dropped_missing}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
