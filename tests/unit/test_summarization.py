from pathlib import Path

import pytest

from documind import config
from documind.domain.errors import (
    EmptyInputError,
    InputTooLongError,
    InputTooShortError,
    ModelError,
    UnsupportedLanguageError,
)
from documind.domain.models import CharacterLimit, SummaryLength
from documind.services.summarization import SummarizationService
from tests.fakes import FakeLanguageDetector, FakeSummarizer, FakeTextExtractor

SHORT_TEXT = "word " * 60


def service(
    model: FakeSummarizer, language: str = "en", pages: tuple[str, ...] = ("",)
) -> SummarizationService:
    return SummarizationService(model, FakeLanguageDetector(language), FakeTextExtractor(*pages))


def sentences(words: int) -> str:
    """Return ten-word sentences in which every word is different."""
    return " ".join(
        f"W{n}" if n % 10 == 0 else f"w{n}." if n % 10 == 9 else f"w{n}" for n in range(words)
    )


def test_short_text_is_summarized_once() -> None:
    model = FakeSummarizer(reply="A short summary .")
    result = service(model).summarize(SHORT_TEXT, SummaryLength.SHORT)
    assert result.text == "A short summary."
    assert (result.source_words, result.summary_words, result.chunks) == (60, 3, 1)
    assert len(model.inputs) == 1


def test_long_text_is_summarized_in_parts_then_together() -> None:
    model = FakeSummarizer()
    text = sentences(2000)
    result = service(model).summarize(text, SummaryLength.SHORT)
    assert result.chunks == 3
    assert len(model.inputs) == 4
    assert " ".join(model.inputs[:3]) == text
    assert all(model.count_tokens(part) <= config.SUMMARY_CHUNK_TOKENS for part in model.inputs)
    assert result.summary_words <= 60


def test_reduction_stops_even_if_the_model_never_shortens() -> None:
    model = FakeSummarizer(reply="same " * 899 + "end.")
    result = service(model).summarize(sentences(1800), SummaryLength.SHORT)
    assert result.chunks == 2
    assert len(model.inputs) == 2 * (config.MAX_REDUCTION_ROUNDS + 1)


def test_longer_choices_allow_longer_summaries() -> None:
    for words in (60, 150, 800):
        limits = []
        for length in SummaryLength:
            model = FakeSummarizer()
            service(model).summarize(sentences(words), length)
            limits += model.limits
        largest = [high for _, high in limits]
        assert largest == sorted(set(largest)), f"choices are not different for {words} words"
        assert all(0 < low < high < words for low, high in limits)


def test_unsupported_numbers_are_reported() -> None:
    model = FakeSummarizer(reply="It cost 25 in 2020.")
    result = service(model).summarize(SHORT_TEXT + "It cost 2.5 in 2020.", SummaryLength.SHORT)
    assert result.unsupported_numbers == ("25",)


@pytest.mark.parametrize(
    ("reply", "expected"),
    [
        ("It opened. It cost 3.2 million", "It opened."),
        ('She said "yes." Then the', 'She said "yes."'),
        ("One . Two !", "One. Two!"),
        ("no full stop at all", "no full stop at all"),
        ("It cost 3.2 million", "It cost 3.2 million"),
    ],
    ids=["cut off", "after a quote", "spacing", "only an unfinished sentence", "decimal point"],
)
def test_unfinished_last_sentence_is_dropped(reply: str, expected: str) -> None:
    result = service(FakeSummarizer(reply=reply)).summarize(SHORT_TEXT, SummaryLength.SHORT)
    assert result.text == expected


@pytest.mark.parametrize("reply", ["", "  \n"])
def test_empty_model_output_is_an_error(reply: str) -> None:
    with pytest.raises(ModelError, match="no text"):
        service(FakeSummarizer(reply=reply)).summarize(SHORT_TEXT, SummaryLength.SHORT)


def test_model_failure_is_passed_on() -> None:
    with pytest.raises(ModelError):
        service(FakeSummarizer(fails=True)).summarize(SHORT_TEXT, SummaryLength.SHORT)


@pytest.mark.parametrize(
    ("text", "language", "error"),
    [
        ("", "en", EmptyInputError),
        ("word " * 49, "en", InputTooShortError),
        ("word " * 10_001, "en", InputTooLongError),
        (SHORT_TEXT, "fr", UnsupportedLanguageError),
    ],
)
def test_bad_input_never_reaches_the_model(
    text: str, language: str, error: type[Exception]
) -> None:
    model = FakeSummarizer()
    with pytest.raises(error):
        service(model, language).summarize(text, SummaryLength.SHORT)
    assert model.inputs == []


def test_a_file_is_summarized_across_pages(tmp_path: Path) -> None:
    path = tmp_path / "in.pdf"
    path.write_bytes(b"%PDF-fake")
    model = FakeSummarizer()
    pages = ("first " * 30, "", "third " * 30)
    result = service(model, pages=pages).summarize_file(path, SummaryLength.MEDIUM)
    assert result.source_words == 60
    assert "first" in model.inputs[0]
    assert "third" in model.inputs[0]


@pytest.mark.parametrize("words", [150, 850, 2500, 6000])
@pytest.mark.parametrize("limit", [100, 400, 1000, 5000])
def test_a_character_limit_is_respected(words: int, limit: int) -> None:
    text = sentences(words)
    limit = min(limit, len(text) * config.MAX_SUMMARY_PERCENT // 100)
    model = FakeSummarizer()
    result = service(model).summarize(text, CharacterLimit(limit))
    assert limit * 0.6 <= len(result.text) <= limit
    assert result.text.endswith(".")
    assert all(0 < low < high for low, high in model.limits)
    assert all(model.count_tokens(part) <= config.SUMMARY_CHUNK_TOKENS for part in model.inputs)


def test_a_long_summary_covers_the_whole_text() -> None:
    model = FakeSummarizer()
    service(model).summarize(sentences(800), CharacterLimit(2000))
    assert len(model.inputs) > 2
    assert " ".join(model.inputs) == sentences(800)


@pytest.mark.parametrize(
    ("characters", "error", "message"),
    [
        (99, InputTooShortError, "at least 100"),
        (5001, InputTooLongError, "at most 5,000"),
        (400, InputTooLongError, "at most 239"),
    ],
    ids=["too small", "too large", "longer than the text allows"],
)
def test_unusable_character_limits_are_explained(
    characters: int, error: type[Exception], message: str
) -> None:
    model = FakeSummarizer()
    with pytest.raises(error, match=message):
        service(model).summarize(SHORT_TEXT, CharacterLimit(characters))
    assert model.inputs == []
