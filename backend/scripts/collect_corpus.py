"""Collect the difficulty corpus (B8.0) from accessible, legally clear sources.

Sources (D-31 deviates: VOA/Gutenberg block automated access, so we use CC-BY
textbooks / open-access journals for the easy-medium band and arXiv for hard):

  * arXiv (open access)                     -> hard     (academic prose)
  * OpenStax textbooks (CC-BY 4.0)          -> easy/medium (textbook prose, chunked)
  * PLOS ONE (CC-BY 4.0)                    -> medium   (peer-reviewed, plainer prose)

Writes PDFs to data/raw/ and a manifest to data/corpus_manifest.json.
Running again with --append adds new documents without touching existing ones.

Usage:
    python scripts/collect_corpus.py --arxiv 50 --textbook 50                 # initial 100
    python scripts/collect_corpus.py --append --arxiv 200 --plos 120 --textbook 80
"""

from __future__ import annotations

import argparse
import json
import re
import time
from pathlib import Path

import fitz
import httpx

ROOT = Path(__file__).resolve().parent.parent.parent
RAW = ROOT / "data" / "raw"
MANIFEST = ROOT / "data" / "corpus_manifest.json"

ARXIV_CATEGORIES = [
    "cs.CL",
    "cs.LG",
    "cs.CV",
    "physics.optics",
    "q-bio.NC",
    "econ.EM",
    "math.ST",
    "cond-mat.soft",
    "cs.RO",
    "physics.soc-ph",
    "cs.AI",
    "cs.IR",
    "stat.ML",
    "physics.app-ph",
    "q-bio.QM",
]
OPENSTAX = {
    "college_physics": "https://assets.openstax.org/oscms-prodcms/media/documents/College_Physics_2e-WEB.pdf",
    "sociology": "https://assets.openstax.org/oscms-prodcms/media/documents/IntroductiontoSociology3e-WEB.pdf",
}
PLOS_SUBJECTS = [
    "Physics",
    "Biology",
    "Medicine",
    "Chemistry",
    "Neuroscience",
    "Computer and Information Sciences",
    "Engineering",
    "Earth Sciences",
]
UA = {"User-Agent": "Mozilla/5.0 (academic corpus builder; research use)"}


def _client() -> httpx.Client:
    return httpx.Client(timeout=180, follow_redirects=True, headers=UA)


def _existing_files() -> set[str]:
    if not RAW.exists():
        return set()
    return {p.name for p in RAW.glob("*.pdf")}


def _load_manifest() -> list[dict]:
    if MANIFEST.exists():
        try:
            return json.loads(MANIFEST.read_text(encoding="utf-8")).get("documents", [])
        except Exception:  # noqa: BLE001
            return []
    return []


# ---------------- arXiv ----------------


def collect_arxiv(
    count: int, client: httpx.Client, manifest: list[dict], existing: set[str]
) -> int:
    if count <= 0:
        return 0
    per_cat = max(8, count // len(ARXIV_CATEGORIES) + 2)
    seen: set[str] = set()
    collected = 0
    for cat in ARXIV_CATEGORIES:
        if collected >= count:
            break
        offset = 0
        # paginate a few pages per category until enough or exhausted
        for _page in range(6):
            if collected >= count:
                break
            try:
                r = client.get(
                    "https://export.arxiv.org/api/query",
                    params={
                        "search_query": f"cat:{cat}",
                        "start": offset,
                        "max_results": per_cat,
                        "sortBy": "submittedDate",
                        "sortOrder": "descending",
                    },
                )
            except Exception as exc:  # noqa: BLE001
                print(f"[arxiv] {cat}@{offset} query failed: {exc}")
                break
            entries = re.findall(r"<entry>(.*?)</entry>", r.text, re.S)
            if not entries:
                break
            offset += per_cat
            for entry in entries:
                if collected >= count:
                    break
                m = re.search(r"<id>http://arxiv.org/abs/([^<]+)</id>", entry)
                if not m:
                    continue
                base_id = re.sub(r"v\d+$", "", m.group(1))
                if base_id in seen:
                    continue
                seen.add(base_id)
                title_m = re.search(r"<title>(.*?)</title>", entry, re.S)
                title = " ".join(title_m.group(1).split()) if title_m else base_id
                dest = RAW / f"arx_{base_id.replace('/', '_')}.pdf"
                if dest.name in existing and dest.stat().st_size > 10_000:
                    # already collected in a prior run: never double-count
                    continue
                try:
                    pdf = client.get(f"https://arxiv.org/pdf/{base_id}")
                    if pdf.content[:5] != b"%PDF-" or len(pdf.content) < 10_000:
                        continue
                    dest.write_bytes(pdf.content)
                    manifest.append(_arx_entry(dest, base_id, title, cat, "hard"))
                    collected += 1
                    if collected % 10 == 0:
                        print(f"[arxiv] {collected}/{count} ...")
                except Exception as exc:  # noqa: BLE001
                    print(f"[arxiv] {base_id} download failed: {exc}")
                time.sleep(0.4)
    return collected


def _arx_entry(dest: Path, base_id: str, title: str, cat: str, level: str) -> dict:
    return {
        "file": dest.name,
        "source": "arxiv",
        "ref": f"https://arxiv.org/abs/{base_id}",
        "title": title,
        "category": cat,
        "license": "arXiv perpetual (open access)",
        "expected_level": level,
    }


# ---------------- OpenStax ----------------


def collect_openstax(
    count: int, client: httpx.Client, manifest: list[dict], existing: set[str]
) -> int:
    if count <= 0:
        return 0
    produced_total = 0
    for name, url in OPENSTAX.items():
        if produced_total >= count:
            break
        full = RAW / f"_full_{name}.pdf"
        if not full.exists() or full.stat().st_size < 1_000_000:
            try:
                print(f"[openstax] downloading {name} ...")
                with client.stream("GET", url) as resp:
                    resp.raise_for_status()
                    with full.open("wb") as fh:
                        for chunk in resp.iter_bytes():
                            fh.write(chunk)
            except Exception as exc:  # noqa: BLE001
                print(f"[openstax] {name} download failed: {exc}")
                continue
        doc = fitz.open(full)
        total_pages = doc.page_count
        span = 10
        start_page = 12
        idx = 0
        produced = 0
        while produced_total < count and start_page < total_pages:
            to_page = min(start_page + span - 1, total_pages - 1)
            out = fitz.open()
            out.insert_pdf(doc, from_page=start_page, to_page=to_page)
            data = out.tobytes()
            out.close()
            probe = fitz.open(stream=data, filetype="pdf")
            chars = sum(len(probe[i].get_text()) for i in range(probe.page_count))
            probe.close()
            start_page = to_page + 1
            if chars < 3000:
                continue
            dest = RAW / f"os_{name}_ch{idx:03d}.pdf"
            level = "easy" if idx % 2 == 0 else "medium"
            if dest.name in existing:
                manifest.append(_os_entry(dest, name, url, idx, to_page, span, level))
                idx += 1
                produced += 1
                produced_total += 1
                continue
            dest.write_bytes(data)
            manifest.append(_os_entry(dest, name, url, idx, to_page, span, level))
            idx += 1
            produced += 1
            produced_total += 1
            print(f"[openstax] {name} ch{idx:03d} ({produced_total}/{count})")
        doc.close()
        full.unlink(missing_ok=True)
    return produced_total


def _os_entry(
    dest: Path, name: str, url: str, idx: int, to_page: int, span: int, level: str
) -> dict:
    return {
        "file": dest.name,
        "source": "openstax",
        "ref": url,
        "title": f"{name} window {idx} (to p{to_page + 1})",
        "category": f"textbook-{name}",
        "license": "CC-BY 4.0 (OpenStax)",
        "expected_level": level,
    }


# ---------------- PLOS ONE ----------------


def collect_plos(count: int, client: httpx.Client, manifest: list[dict], existing: set[str]) -> int:
    if count <= 0:
        return 0
    collected = 0
    seen: set[str] = set()
    per_subject = max(10, count // len(PLOS_SUBJECTS) + 3)
    for subject in PLOS_SUBJECTS:
        if collected >= count:
            break
        start = 0
        for _page in range(8):
            if collected >= count:
                break
            try:
                r = client.get(
                    "https://api.plos.org/search",
                    params={
                        "q": f'doc_type:full AND subject:"{subject}"',
                        "fl": "id,title",
                        "rows": per_subject,
                        "start": start,
                        "wt": "json",
                    },
                )
                docs = r.json()["response"]["docs"]
            except Exception as exc:  # noqa: BLE001
                print(f"[plos] {subject}@{start} failed: {exc}")
                break
            if not docs:
                break
            start += per_subject
            for d in docs:
                if collected >= count:
                    break
                pid = d.get("id", "")
                if not pid or pid in seen:
                    continue
                seen.add(pid)
                safe = pid.replace("/", "_").replace(".", "_")
                dest = RAW / f"plos_{safe}.pdf"
                if dest.name in existing and dest.stat().st_size > 10_000:
                    manifest.append(_plos_entry(dest, pid, d.get("title", ""), subject))
                    collected += 1
                    continue
                try:
                    pdf = client.get(
                        "https://journals.plos.org/plosone/article/file",
                        params={"id": pid, "type": "printable"},
                    )
                    if pdf.content[:5] != b"%PDF-" or len(pdf.content) < 10_000:
                        continue
                    dest.write_bytes(pdf.content)
                    manifest.append(_plos_entry(dest, pid, d.get("title", ""), subject))
                    collected += 1
                    if collected % 10 == 0:
                        print(f"[plos] {collected}/{count} ...")
                except Exception as exc:  # noqa: BLE001
                    print(f"[plos] {pid} download failed: {exc}")
                time.sleep(0.2)
    return collected


def _plos_entry(dest: Path, pid: str, title, subject: str) -> dict:
    return {
        "file": dest.name,
        "source": "plos",
        "ref": f"https://doi.org/{pid}",
        "title": title or pid,
        "category": f"plos-{subject}",
        "license": "CC-BY 4.0 (PLOS ONE)",
        "expected_level": "medium",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--arxiv", type=int, default=50)
    parser.add_argument("--textbook", type=int, default=50)
    parser.add_argument("--plos", type=int, default=0)
    parser.add_argument("--append", action="store_true", help="add to existing manifest/files")
    args = parser.parse_args()

    RAW.mkdir(parents=True, exist_ok=True)
    existing = _existing_files()
    if args.append:
        manifest = _load_manifest()
        base_count = len(manifest)
    else:
        manifest = []
        base_count = 0

    with _client() as client:
        n_arx = collect_arxiv(args.arxiv, client, manifest, existing)
        n_txt = collect_openstax(args.textbook, client, manifest, existing)
        n_plos = collect_plos(args.plos, client, manifest, existing)

    # dedupe by file name (pagination can overlap prior runs) and drop missing files
    seen: set[str] = set()
    deduped: list[dict] = []
    for d in manifest:
        name = d["file"]
        if name in seen or not (RAW / name).exists():
            continue
        seen.add(name)
        deduped.append(d)
    manifest = deduped

    by_source: dict[str, int] = {}
    for d in manifest:
        by_source[d["source"]] = by_source.get(d["source"], 0) + 1
    payload = {
        "generated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "total": len(manifest),
        "by_source": by_source,
        "added_this_run": {"arxiv": n_arx, "openstax": n_txt, "plos": n_plos},
        "documents": manifest,
    }
    MANIFEST.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"[corpus] total={len(manifest)} (was {base_count}); "
        f"added arxiv={n_arx} openstax={n_txt} plos={n_plos} -> {MANIFEST}"
    )
    return 0 if manifest else 1


if __name__ == "__main__":
    raise SystemExit(main())
