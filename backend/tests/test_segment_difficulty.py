from __future__ import annotations

from app.services import difficulty_model
from app.services.extract import TextBlock
from app.services.segment import segment_blocks, split_sentences


def test_abbreviation_does_not_split_sentence() -> None:
    text = "Results hold for many formats, e.g. Figure 3 shows the trend clearly."
    spans = split_sentences(text)
    assert len(spans) == 1


def test_sentence_boundary_still_splits() -> None:
    text = "This is one sentence. This is another sentence."
    spans = split_sentences(text)
    assert len(spans) == 2
    assert spans[0].text == "This is one sentence."


def test_initial_is_not_a_sentence_boundary() -> None:
    text = "The study by J. Smith reports similar findings. It was replicated."
    spans = split_sentences(text)
    assert len(spans) == 2


def test_segment_carries_page_and_bbox_from_blocks() -> None:
    """FIX-19: each paragraph keeps its own page/bbox even with skipped blocks."""
    blocks = [
        TextBlock(
            text="First paragraph with enough words here to count.", page_no=1, bbox=(1, 2, 3, 4)
        ),
        TextBlock(text="   ", page_no=1, bbox=(0, 0, 0, 0)),
        TextBlock(text="Second paragraph on page two appears later.", page_no=2, bbox=(5, 6, 7, 8)),
    ]
    paragraphs = segment_blocks(blocks)
    assert len(paragraphs) == 2
    assert paragraphs[0].page_no == 1
    assert paragraphs[1].page_no == 2
    assert paragraphs[1].bbox == (5, 6, 7, 8)


def test_fog_backend_label_without_artifact(monkeypatch, tmp_path) -> None:
    """No trained artifact and no encoder -> Fog fallback, labelled within the
    D-29 enum {deberta+lr, surface+lr, fog} (plan B6.11)."""
    monkeypatch.setattr(
        "app.services.difficulty_model.settings.difficulty_calibration_dir", tmp_path
    )
    difficulty_model.reset_for_tests()
    text = (
        "Reading comprehension depends on many interacting factors. The surface structure "
        "of a sentence and the familiarity of its words shape the effort a reader invests "
        "when working through a dense academic paragraph about reading behaviour."
    )
    result = difficulty_model.score_paragraph(text)
    assert result["model_used"] == "fog"
    assert result["intrinsic_confidence"] == "low"
    assert difficulty_model.active_backend() == "fog"
    difficulty_model.reset_for_tests()
