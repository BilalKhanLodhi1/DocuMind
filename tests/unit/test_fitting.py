import pytest

from documind.domain.fitting import fit_sentences, whole_sentences


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("One. Two! Three?", ["One.", "Two!", "Three?"]),
        ("Dr. Khan met J. Smith. They spoke.", ["Dr. Khan met J. Smith.", "They spoke."]),
        ("It cost 3.2 million. Sales rose.", ["It cost 3.2 million.", "Sales rose."]),
        ('She said "yes." Then she left.', ['She said "yes."', "Then she left."]),
        ("Use tools, e.g. Word. Save it.", ["Use tools, e.g. Word.", "Save it."]),
        ("Unclear. so it stays together.", ["Unclear. so it stays together."]),
        ("  ", []),
    ],
)
def test_whole_sentences(text: str, expected: list[str]) -> None:
    assert whole_sentences(text) == expected


def test_best_combination_is_found() -> None:
    # 20 + 1 + 9 = 30 characters. Taking sentences in order would stop at 20 + 1 + 5 = 26.
    sentences = ["a" * 19 + ".", "bbbb.", "cccccccc."]
    assert fit_sentences(sentences, 30) == f"{sentences[0]} {sentences[2]}"


def test_earlier_sentences_win_when_equally_close() -> None:
    sentences = ["a" * 97 + ".", "b" * 99 + "."]
    assert fit_sentences(sentences, 100) == sentences[0]


def test_order_is_kept_and_repeats_are_removed() -> None:
    assert fit_sentences(["One.", "Two.", "One.", " "], 100) == "One. Two."


@pytest.mark.parametrize(
    ("sentence", "limit", "expected"),
    [
        ("The bridge is closed.", 12, "The bridge…"),
        ("The bridge is closed.", 11, "The bridge…"),
        ("The bridge, which is old.", 13, "The bridge…"),
        ("Incomprehensibilities.", 6, "Incom…"),
    ],
)
def test_a_sentence_that_cannot_fit_is_shortened(sentence: str, limit: int, expected: str) -> None:
    assert fit_sentences([sentence], limit) == expected


def test_the_limit_is_never_exceeded() -> None:
    sentences = [("word" * (n % 7 + 1) + " x" * (n * 5 % 23)).strip() + "." for n in range(25)]
    for limit in range(1, 700):
        result = fit_sentences(sentences, limit)
        assert 0 < len(result) <= limit
        # With this many sentences a close match always exists above 100 characters.
        assert limit < 100 or len(result) >= limit * 0.95 or len(result) == len(" ".join(sentences))


@pytest.mark.parametrize(("sentences", "limit"), [(["One."], 0), ([], 10), ([" "], 10)])
def test_impossible_requests_are_refused(sentences: list[str], limit: int) -> None:
    with pytest.raises(ValueError, match="at least"):
        fit_sentences(sentences, limit)
