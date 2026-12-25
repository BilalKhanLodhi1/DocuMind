import pytest

from documind.domain.errors import EmptyInputError, InvalidPageRangeError
from documind.domain.models import PageRange
from documind.domain.page_ranges import fill_gaps, group_pages, parse_ranges


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("1-3,5,8-10", [(1, 3), (5, 5), (8, 10)]),
        (" 1 - 3 , 5 ", [(1, 3), (5, 5)]),
        ("10", [(10, 10)]),
        ("5,1-2", [(5, 5), (1, 2)]),
        ("1-3,2-4", [(1, 3), (2, 4)]),
    ],
    ids=["mixed", "spaces", "last page", "user order kept", "overlap allowed"],
)
def test_parses_valid_ranges(text: str, expected: list[tuple[int, int]]) -> None:
    assert parse_ranges(text, total=10) == tuple(PageRange(*pair) for pair in expected)


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("0", "start at 1"),
        ("0-3", "start at 1"),
        ("5-2", "backwards"),
        ("11", "last page is 10"),
        ("8-11", "last page is 10"),
        ("a-b", "not a page range"),
        ("-3", "not a page range"),
        ("1-2-3", "not a page range"),
        ("1.5", "not a page range"),
        ("\u0663", "not a page range"),
        ("9" * 5000, "not a page range"),
        ("1,,2", "extra commas"),
        ("1,", "extra commas"),
        ("1-3,1-3", "listed twice"),
    ],
)
def test_rejects_invalid_ranges(text: str, message: str) -> None:
    with pytest.raises(InvalidPageRangeError, match=message) as caught:
        parse_ranges(text, total=10)
    assert len(str(caught.value)) < 100


@pytest.mark.parametrize("text", ["", "  \n"])
def test_rejects_blank_text(text: str) -> None:
    with pytest.raises(EmptyInputError):
        parse_ranges(text, total=10)


def test_requires_a_positive_total() -> None:
    with pytest.raises(ValueError, match="total"):
        parse_ranges("1", total=0)


@pytest.mark.parametrize(
    ("labels", "expected"),
    [
        ("", []),
        ("a", [(1, 1, "a")]),
        ("aaa", [(1, 3, "a")]),
        ("aba", [(1, 1, "a"), (2, 2, "b"), (3, 3, "a")]),
        ("aabbb", [(1, 2, "a"), (3, 5, "b")]),
    ],
)
def test_groups_neighbouring_pages(labels: str, expected: list[tuple[int, int, str]]) -> None:
    assert group_pages(labels) == tuple((PageRange(s, e), label) for s, e, label in expected)


def test_groups_cover_every_page_once() -> None:
    labels = "aabacccbba"
    pages = [p for r, _ in group_pages(labels) for p in range(r.start, r.end + 1)]
    assert pages == list(range(1, len(labels) + 1))


@pytest.mark.parametrize(
    ("labels", "expected"),
    [
        (["a", None, "b"], ("a", "a", "b")),
        ([None, None, "b", None], ("b", "b", "b", "b")),
        (["a", "b"], ("a", "b")),
        ([None, None], None),
        ([], None),
    ],
    ids=["takes the page before", "start takes the next", "no gaps", "no labels", "no pages"],
)
def test_fills_gaps(labels: list[str | None], expected: tuple[str, ...] | None) -> None:
    assert fill_gaps(labels) == expected
