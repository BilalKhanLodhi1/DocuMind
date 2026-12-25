import pytest

from evaluation.scoring import accuracy, boundaries, precision_recall, words_kept


def test_accuracy() -> None:
    assert accuracy([("a", "a"), ("a", "b")]) == 0.5


def test_boundaries_are_the_first_pages_of_later_documents() -> None:
    assert boundaries([1, 2, 3]) == {2, 4}
    assert boundaries([4]) == set()


@pytest.mark.parametrize(
    ("expected", "found", "result"),
    [
        ({2, 4}, {2, 4}, (1.0, 1.0)),
        ({2, 4}, {2}, (1.0, 0.5)),
        ({2}, {2, 3}, (0.5, 1.0)),
        ({2}, set(), (0.0, 0.0)),
        (set(), set(), (1.0, 1.0)),
    ],
)
def test_precision_and_recall(
    expected: set[int], found: set[int], result: tuple[float, float]
) -> None:
    assert precision_recall(expected, found) == result


def test_words_kept_counts_repeated_words() -> None:
    assert words_kept("one two two", "Two, one.") == pytest.approx(2 / 3)
    assert words_kept("one two", "two extra one") == 1.0
