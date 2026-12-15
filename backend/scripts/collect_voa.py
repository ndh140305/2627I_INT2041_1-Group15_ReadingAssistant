"""Collect easy-band text from VOA Learning English (B8.0, D-31).

Only text "produced exclusively by the Voice of America" is public domain (VOA
Terms of Use, Copyright Statement 1); Associated Press and other wire material
is copyrighted. Articles whose credit line names a wire service (e.g. "The
Associated Press reported this story") are therefore skipped, and every kept
article's credit line is stored in the manifest for review.

Access follows robots.txt: links come only from section front pages and the
sitemaps robots.txt announces (no ``?p=`` paging, no date archives), with a
delay between requests.

Each article is cleaned (no audio widgets, sub-headings, sign-off, credit line
or "Words in This Story" glossary) and **reflowed** (D-31): consecutive VOA
paragraphs are joined until they reach a target length drawn from the
paragraph-length distribution of the PDF corpus (prose paragraphs of
``data/raw`` under the ingest segmenter), so web and PDF paragraphs are alike.

Usage (from backend/):
    python scripts/collect_voa.py --pdf-dir ../data/raw --out ../data/raw_easy \\
        --articles 40 --cache <folder for downloaded html>
Writes ``voaNN_<slug>.txt`` (paragraphs separated by a blank line) and
``voa_manifest.csv``.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import html
import random
import re
import sys
import time
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

BASE = "https://learningenglish.voanews.com"
USER_AGENT = "Mozilla/5.0 (compatible; course-project-corpus/1.0)"
SECTIONS = ["/z/1579", "/z/955"]  # Science & Technology, Health & Lifestyle
SITEMAPS = ["/sitemap_428_latest.xml.gz", "/sitemap_428_news.xml.gz"]
# Full archive sitemaps (no category info): only links whose URL slug has a
# science/health keyword are read, to keep the crawl small.
ARCHIVE_SITEMAPS = [f"/sitemap_428_{n}.xml.gz" for n in (1, 2, 3, 4)]
SCIENCE_SLUG = re.compile(
    r"scien|research|study|studies|space|planet|moon|mars|star|nasa|climate|weather|"
    r"ocean|animal|species|bird|fish|insect|plant|brain|health|disease|virus|vaccine|"
    r"medic|doctor|cancer|robot|technolog|computer|energy|solar|earth|volcano|fossil|"
    r"dinosaur|gene|dna|physic|chemi|biolog|invent|telescope|satellite|rocket"
)
DEFAULT_CATEGORIES = ("Science & Technology", "Health & Lifestyle")

WIRE_SERVICES = re.compile(
    r"associated press|\bAP\b|reuters|agence france|\bAFP\b|bloomberg|united press",
    re.IGNORECASE,
)
_CREDIT = re.compile(
    r"(reported (this|the) story|wrote this story|adapted (it|this|the (story|report))"
    r"|based on (a )?reports?|for VOA Learning English|edited by)",
    re.IGNORECASE,
)
_SIGN_OFF = re.compile(r"^(I[’']m|I am|And I[’']m) [A-Z][\w.\-’' ]{1,40}\.?$")
_ARTICLE_LINK = re.compile(
    r'(?:href="|<loc>)(?:https://learningenglish\.voanews\.com)?(/a/[^"<]+\.html)'
)
_WORDS = re.compile(r"[^\W\d_]+(?:['’-][^\W\d_]+)*")
MIN_PROSE_WORDS = 8
MIN_CHUNK_WORDS = 15


@dataclass
class Article:
    url: str
    title: str
    categories: list[str]
    paragraphs: list[str]
    credit: str = ""
    wire: bool = False
    extra: dict = field(default_factory=dict)


def n_words(text: str) -> int:
    return len(_WORDS.findall(text))


def _text(fragment: str) -> str:
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", fragment))).strip()


def article_links(page: str) -> list[str]:
    seen: dict[str, None] = {}
    for link in _ARTICLE_LINK.findall(page):
        seen.setdefault(link, None)
    return list(seen)


def science_slug(link: str) -> bool:
    """True when the article URL slug names a science/health topic."""
    parts = link.strip("/").split("/")
    return len(parts) >= 3 and bool(SCIENCE_SLUG.search(parts[1].lower()))


def is_credit(text: str) -> bool:
    return bool(_CREDIT.search(text)) and n_words(text) <= 60


def parse_article(page: str, url: str) -> Article:
    """Title, categories, body paragraphs and credit line of one article page."""
    title_match = re.search(r"<title>([^<]*)</title>", page)
    title = _text(title_match.group(1)) if title_match else ""
    categories = [_text(c) for c in re.findall(r'article-categories__text">([^<]+)<', page)]

    start = page.find('class="wsw"')
    body = page[start:] if start >= 0 else ""
    for marker in ('class="article-categories"', ">Words in This Story<"):
        cut = body.find(marker)
        if cut >= 0:
            body = body[:cut]

    paragraphs: list[str] = []
    credit = ""
    for raw in re.findall(r"<p[^>]*>(.*?)</p>", body, flags=re.S):
        text = _text(raw)
        if not text or set(text) <= set("_-—– "):
            continue
        if is_credit(text):
            credit = (credit + " " + text).strip()
            continue
        if _SIGN_OFF.match(text):
            continue
        if text.lower().startswith("no media source"):
            continue
        if n_words(text) < MIN_PROSE_WORDS and not text.rstrip().endswith((".", "?", "!", "”")):
            continue  # sub-heading
        paragraphs.append(text)
    return Article(
        url=url,
        title=title,
        categories=categories,
        paragraphs=paragraphs,
        credit=credit,
        wire=bool(WIRE_SERVICES.search(credit)),
    )


def reflow(paragraphs: list[str], lengths: list[int], rng: random.Random) -> list[str]:
    """Join consecutive paragraphs until each chunk reaches a sampled target length.

    A trailing chunk shorter than ``MIN_CHUNK_WORDS`` is merged into the previous
    one. Paragraph order and wording are unchanged.
    """
    chunks: list[str] = []
    current: list[str] = []
    target = rng.choice(lengths)
    for paragraph in paragraphs:
        current.append(paragraph)
        if n_words(" ".join(current)) >= target:
            chunks.append(" ".join(current))
            current = []
            target = rng.choice(lengths)
    if current:
        tail = " ".join(current)
        if chunks and n_words(tail) < MIN_CHUNK_WORDS:
            chunks[-1] = chunks[-1] + " " + tail
        else:
            chunks.append(tail)
    return chunks


def pdf_paragraph_lengths(pdf_dir: Path) -> list[int]:
    from app.services.difficulty import is_prose
    from app.services.extract import extract_document
    from app.services.segment import segment_blocks

    lengths: list[int] = []
    for path in sorted(pdf_dir.glob("*.pdf")):
        for span in segment_blocks(extract_document(path, max_pages=400).blocks):
            if is_prose(span.text):
                lengths.append(n_words(span.text))
    if not lengths:
        raise SystemExit(f"no prose paragraphs found in {pdf_dir}")
    return lengths


def percentile(values: list[int], q: float) -> float:
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round(q * (len(ordered) - 1))))
    return ordered[index]


def slug(url: str) -> str:
    name = url.rstrip("/").split("/")[-2] if url.count("/") >= 3 else url
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:50]


class Fetcher:
    def __init__(self, cache: Path | None, delay: float) -> None:
        self.cache = cache
        self.delay = delay
        self._last = 0.0
        if cache:
            cache.mkdir(parents=True, exist_ok=True)

    def get(self, path: str) -> str:
        key = re.sub(r"[^A-Za-z0-9._-]+", "_", path.strip("/")) or "index"
        cached = self.cache / key if self.cache else None
        if cached and cached.exists():
            data = cached.read_bytes()
        else:
            wait = self.delay - (time.monotonic() - self._last)
            if wait > 0:
                time.sleep(wait)
            request = urllib.request.Request(BASE + path, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(request, timeout=30) as response:
                data = response.read()
            self._last = time.monotonic()
            if cached:
                cached.write_bytes(data)
        if path.endswith(".gz"):
            data = gzip.decompress(data)
        return data.decode("utf-8", errors="replace")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--pdf-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--articles", type=int, default=40, help="articles to keep")
    parser.add_argument("--max-fetch", type=int, default=200, help="article pages to read")
    parser.add_argument("--category", action="append", help="accepted category, repeat")
    parser.add_argument("--cache", type=Path, help="folder to keep downloaded pages")
    parser.add_argument("--delay", type=float, default=2.0, help="seconds between requests")
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument(
        "--archive", action="store_true", help="also use archive sitemaps (slug-filtered)"
    )
    args = parser.parse_args(argv)
    categories = set(args.category or DEFAULT_CATEGORIES)

    lengths = pdf_paragraph_lengths(args.pdf_dir)
    print(
        f"[voa] PDF prose paragraphs: {len(lengths)}, words p50={percentile(lengths, 0.5)}"
        f" p90={percentile(lengths, 0.9)}"
    )

    fetcher = Fetcher(args.cache, args.delay)
    links: dict[str, None] = {}
    for path in SECTIONS + SITEMAPS:
        try:
            for link in article_links(fetcher.get(path)):
                links.setdefault(link, None)
        except OSError as exc:
            print(f"[voa] skip {path}: {exc}")
    if args.archive:
        for path in ARCHIVE_SITEMAPS:
            try:
                for link in article_links(fetcher.get(path)):
                    if science_slug(link):
                        links.setdefault(link, None)
            except OSError as exc:
                print(f"[voa] skip {path}: {exc}")
    print(f"[voa] candidate article links: {len(links)}")

    args.out.mkdir(parents=True, exist_ok=True)
    kept: list[tuple[str, Article, list[str]]] = []
    skipped = {"category": 0, "wire": 0, "no_credit": 0, "short": 0, "error": 0}
    for link in list(links)[: args.max_fetch]:
        if len(kept) >= args.articles:
            break
        try:
            article = parse_article(fetcher.get(link), BASE + link)
        except OSError:
            skipped["error"] += 1
            continue
        if not categories & set(article.categories):
            skipped["category"] += 1
            continue
        if not article.credit:
            skipped["no_credit"] += 1  # cannot tell who produced it
            continue
        if article.wire:
            skipped["wire"] += 1
            continue
        if sum(n_words(p) for p in article.paragraphs) < 150:
            skipped["short"] += 1
            continue
        doc_id = f"voa{len(kept) + 1:02d}"
        rng = random.Random(f"{args.seed}:{link}")
        chunks = reflow(article.paragraphs, lengths, rng)
        name = f"{doc_id}_{slug(link)}.txt"
        (args.out / name).write_text("\n\n".join(chunks) + "\n", encoding="utf-8")
        kept.append((name, article, chunks))
        print(f"[voa] {doc_id}: {article.title[:60]} ({len(chunks)} đoạn)")

    with (args.out / "voa_manifest.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            ["file", "url", "title", "categories", "credit", "paragraphs", "words", "license"]
        )
        for name, article, chunks in kept:
            writer.writerow(
                [
                    name,
                    article.url,
                    article.title,
                    "; ".join(article.categories),
                    article.credit,
                    len(chunks),
                    sum(n_words(c) for c in chunks),
                    "public domain (VOA, produced exclusively by VOA)",
                ]
            )
    all_chunks = [n_words(c) for _, _, chunks in kept for c in chunks]
    print(f"[voa] kept {len(kept)} articles, {len(all_chunks)} paragraphs; skipped {skipped}")
    if all_chunks:
        print(
            f"[voa] reflowed words p50={percentile(all_chunks, 0.5)}"
            f" p90={percentile(all_chunks, 0.9)}"
        )
    return 0 if kept else 1


if __name__ == "__main__":
    raise SystemExit(main())
