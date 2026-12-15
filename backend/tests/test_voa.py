"""B8.0: VOA Learning English collector (parsing, licence filter, reflow). No network."""

from __future__ import annotations

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import collect_voa as voa  # noqa: E402

BODY = " ".join(["word"] * 30) + "."


def _page(credit: str, categories=("Science &amp; Technology",)) -> str:
    cats = "".join(f'<span class="article-categories__text">{c}</span>' for c in categories)
    return f"""<html><head><title>Moon Landings Explained</title></head><body>
    <div class="wsw">
      <p>No media source currently available</p>
      <ul><li>128 kbps | MP3</li></ul>
      <p>Many years have passed since the first spacecraft landed on the moon. {BODY}</p>
      <p>First victories</p>
      <p>The Soviet Union&#8217;s Luna 9 spacecraft was the first to land. {BODY}</p>
      <p>I&#8217;m Bryan Lynn.</p>
      <p>{credit}</p>
      <p>____________________________________________________</p>
      <h2>Words in This Story</h2>
      <p>mission &#8211; n. the flight of a spacecraft to perform a task</p>
    </div>
    <div class="article-categories">{cats}</div>
    <p>Share</p></body></html>"""


def test_parse_keeps_body_and_drops_furniture() -> None:
    article = voa.parse_article(_page("Bryan Lynn wrote this story for VOA Learning English."), "u")
    assert article.title == "Moon Landings Explained"
    assert article.categories == ["Science & Technology"]
    assert len(article.paragraphs) == 2
    assert article.paragraphs[0].startswith("Many years have passed")
    assert article.paragraphs[1].startswith("The Soviet Union’s Luna 9")
    assert article.credit == "Bryan Lynn wrote this story for VOA Learning English."
    assert article.wire is False


def test_wire_service_credit_is_flagged() -> None:
    for credit in (
        "The Associated Press reported this story. Bryan Lynn adapted the report for VOA"
        " Learning English.",
        "Dan Novak adapted this story for VOA Learning English based on reports from Reuters.",
        "Anna Matteo wrote this story for Learning English based on reports from AFP.",
    ):
        assert voa.parse_article(_page(credit), "u").wire is True, credit


def test_voa_only_credit_is_not_wire() -> None:
    credit = "Hai Do wrote this story for VOA Learning English based on reports from VOA News."
    assert voa.parse_article(_page(credit), "u").wire is False


def test_article_links_from_section_and_sitemap() -> None:
    page = (
        '<a href="/a/moon-landings/8001341.html">x</a><a href="/a/moon-landings/8001341.html">'
        "<loc>https://learningenglish.voanews.com/a/new-vaccine/8001999.html</loc>"
        '<a href="/z/1579">section</a>'
    )
    assert voa.article_links(page) == [
        "/a/moon-landings/8001341.html",
        "/a/new-vaccine/8001999.html",
    ]


def test_reflow_reaches_target_lengths_without_changing_text() -> None:
    paragraphs = [f"Sentence number {i} has exactly seven words." for i in range(20)]
    # "Sentence number N has exactly seven words." -> 6 words + the digit is not a word
    rng = random.Random(1)
    chunks = voa.reflow(paragraphs, [20], rng)
    assert " ".join(chunks) == " ".join(paragraphs)  # order and wording unchanged
    assert all(voa.n_words(c) >= 20 for c in chunks[:-1])
    assert all(voa.n_words(c) >= voa.MIN_CHUNK_WORDS for c in chunks)


def test_reflow_merges_short_tail_into_previous_chunk() -> None:
    paragraphs = ["one two three four five six seven eight nine ten."] * 3 + ["Short tail."]
    chunks = voa.reflow(paragraphs, [30], random.Random(0))
    assert len(chunks) == 1
    assert chunks[0].endswith("Short tail.")


def test_slug_and_percentile() -> None:
    assert voa.slug("/a/a-short-history-of-spacecraft-landings/8001341.html") == (
        "a-short-history-of-spacecraft-landings"
    )
    assert voa.percentile([10, 20, 30, 40, 50], 0.5) == 30


def test_science_slug_filter() -> None:
    assert voa.science_slug("/a/study-shows-how-earth-orbit-affects-ice-ages/7000.html")
    assert voa.science_slug("/a/new-vaccine-trial/8001999.html")
    assert not voa.science_slug("/a/everyday-grammar-phrasal-verbs/123.html")
    assert not voa.science_slug("/z/1579")
