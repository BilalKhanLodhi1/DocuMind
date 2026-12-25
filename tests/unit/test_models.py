import dataclasses

import pytest

from documind.domain.models import (
    CharacterLimit,
    Classification,
    Document,
    PageRange,
    SplitSuggestion,
    Summary,
)


@pytest.mark.parametrize(("start", "end"), [(0, 1), (-1, 2), (3, 2)])
def test_page_range_rejects_invalid_bounds(start: int, end: int) -> None:
    with pytest.raises(ValueError, match="invalid page range"):
        PageRange(start, end)


def test_page_range_length_and_text() -> None:
    assert len(PageRange(2, 4)) == 3
    assert str(PageRange(2, 4)) == "2-4"
    assert str(PageRange(5, 5)) == "5"


def test_document_needs_a_page_but_allows_a_blank_one() -> None:
    with pytest.raises(ValueError, match="at least one page"):
        Document("empty.pdf", ())
    assert Document("a.pdf", ("one", "", "three")).text == "one\n\n\n\nthree"


def test_values_cannot_be_changed() -> None:
    with pytest.raises(dataclasses.FrozenInstanceError):
        PageRange(1, 2).start = 5  # type: ignore[misc]


def test_summary_rejects_blank_text_and_zero_counts() -> None:
    with pytest.raises(ValueError, match="blank"):
        Summary("  ", source_words=60, summary_words=1, chunks=1)
    with pytest.raises(ValueError, match="at least 1"):
        Summary("Fine.", source_words=60, summary_words=1, chunks=0)


def test_classification_accepts_sorted_scores() -> None:
    result = Classification("invoice", 0.8, (("invoice", 0.8), ("letter", 0.2)))
    assert result.scores[0] == (result.label, result.confidence)


@pytest.mark.parametrize(
    ("label", "confidence", "scores"),
    [
        ("invoice", 1.2, (("invoice", 1.2),)),
        ("invoice", float("nan"), (("invoice", float("nan")),)),
        ("invoice", 0.5, (("invoice", 0.5), ("letter", -0.1))),
        ("letter", 0.2, (("letter", 0.2), ("invoice", 0.8))),
        ("letter", 0.8, (("invoice", 0.8), ("letter", 0.2))),
        ("invoice", 0.8, ()),
    ],
    ids=["above 1", "not a number", "negative", "unsorted", "wrong label", "no scores"],
)
def test_classification_rejects_inconsistent_scores(
    label: str, confidence: float, scores: tuple[tuple[str, float], ...]
) -> None:
    with pytest.raises(ValueError, match=r"probability|sorted|match"):
        Classification(label, confidence, scores)


def test_split_suggestion_rejects_invalid_confidence() -> None:
    with pytest.raises(ValueError, match="probability"):
        SplitSuggestion(PageRange(1, 2), "invoice", 1.5)


def test_split_suggestion_rejects_unclear_pages_outside_the_range() -> None:
    with pytest.raises(ValueError, match="in the range"):
        SplitSuggestion(PageRange(1, 2), "invoice", 0.9, unclear_pages=(3,))


def test_a_character_limit_is_at_least_one() -> None:
    assert CharacterLimit(1).characters == 1
    with pytest.raises(ValueError, match="at least 1"):
        CharacterLimit(0)
