import pytest

from documind.domain.summary_check import find_unsupported_numbers


@pytest.mark.parametrize(
    ("source", "summary", "expected"),
    [
        ("It took 14 months.", "It took 14 months.", ()),
        ("It took 14 months.", "It took 15 months.", ("15",)),
        ("It cost 1,250,000.", "It cost 1250000.", ()),
        ("It cost 2.5 million.", "It cost 2.50 million.", ()),
        ("It cost 2.5 million.", "It cost 25 million.", ("25",)),
        ("There were 140 people.", "There were 14 people.", ("14",)),
        ("No numbers.", "Up 9, then 7, then 9.0.", ("9", "7")),
        ("Open until 9pm.", "It closes at 9 pm.", ()),
        ("Pages 1,2,3.", "Page 2.", ()),
        ("It took 14 months.", "It took a while.", ()),
    ],
    ids=[
        "supported",
        "changed",
        "thousands separator",
        "trailing zero",
        "lost decimal point",
        "part of a longer number",
        "reported once, in order",
        "attached to a word",
        "comma list",
        "no numbers in summary",
    ],
)
def test_finds_unsupported_numbers(source: str, summary: str, expected: tuple[str, ...]) -> None:
    assert find_unsupported_numbers(source, summary) == expected


def test_known_limit_numbers_as_words_are_not_matched() -> None:
    assert find_unsupported_numbers("It took fourteen months.", "It took 14 months.") == ("14",)
