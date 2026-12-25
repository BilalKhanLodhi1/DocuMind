import pytest

from documind.domain.chunking import chunk_text, split_sentences


def words(text: str) -> int:
    return len(text.split())


def test_splits_sentences_and_paragraphs() -> None:
    assert split_sentences("One. Two!  Three?\nFour\n\nFive") == [
        "One.",
        "Two!",
        "Three?",
        "Four",
        "Five",
    ]


def test_decimal_numbers_do_not_end_a_sentence() -> None:
    assert split_sentences("It cost 3.2 million. Then it closed.") == [
        "It cost 3.2 million.",
        "Then it closed.",
    ]


def test_short_text_is_one_chunk() -> None:
    assert chunk_text("One two. Three four.", 10, words) == ["One two. Three four."]


def test_text_exactly_at_the_limit_is_one_chunk() -> None:
    assert chunk_text("One two. Three four.", 4, words) == ["One two. Three four."]


def test_chunks_end_between_sentences() -> None:
    assert chunk_text("A b c. D e. F g h.", 5, words) == ["A b c. D e.", "F g h."]


@pytest.mark.parametrize("text", ["", " \n\n "])
def test_blank_text_has_no_chunks(text: str) -> None:
    assert chunk_text(text, 5, words) == []


@pytest.mark.parametrize("limit", [1, 2, 3, 7, 50])
def test_every_chunk_fits_and_no_text_is_lost(limit: int) -> None:
    text = "Short one. " + "word " * 23 + "end. Another short sentence! " + "x " * 9
    chunks = chunk_text(text, limit, words)
    assert all(1 <= words(chunk) <= limit for chunk in chunks)
    assert " ".join(chunks).split() == text.split()


def test_a_word_longer_than_the_limit_is_split_by_characters() -> None:
    chunks = chunk_text("ab " + "z" * 25 + " cd", 10, len)
    assert all(len(chunk) <= 10 for chunk in chunks)
    assert "".join("".join(chunks).split()) == "ab" + "z" * 25 + "cd"


def test_impossible_limits_are_rejected_instead_of_looping() -> None:
    with pytest.raises(ValueError, match="at least 1"):
        chunk_text("text", 0, words)
    with pytest.raises(ValueError, match="single character"):
        chunk_text("text", 1, lambda text: len(text) + 1)
