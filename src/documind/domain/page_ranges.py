"""Reading page ranges typed by a user, and grouping pages by label."""

import re
from collections.abc import Sequence
from itertools import groupby

from documind.domain.errors import EmptyInputError, InvalidPageRangeError
from documind.domain.models import PageRange

# At most six digits: int() rejects extremely long numbers with its own error.
_RANGE = re.compile(r"([0-9]{1,6})(?:\s*-\s*([0-9]{1,6}))?")


def parse_ranges(text: str, total: int) -> tuple[PageRange, ...]:
    """Turn text such as ``"1-3, 5"`` into page ranges.

    Requires: ``total >= 1``, the number of pages in the document.
    Ensures: every range lies within the document, in the order the user typed.
        Ranges may overlap, because one page can be wanted in two files, but the
        same range cannot appear twice.
    Raises: ``EmptyInputError`` for blank text, ``InvalidPageRangeError`` for
        anything malformed, repeated or outside the document.
    """
    if total < 1:
        raise ValueError("total must be at least 1")
    if not text.strip():
        raise EmptyInputError("Enter the pages to extract, for example 1-3,5.")

    ranges: list[PageRange] = []
    for part in text.split(","):
        page_range = _parse_one(part.strip(), total)
        if page_range in ranges:
            raise InvalidPageRangeError(f"The range {page_range} is listed twice.")
        ranges.append(page_range)
    return tuple(ranges)


def _parse_one(part: str, total: int) -> PageRange:
    if not part:
        raise InvalidPageRangeError("There is an empty range. Check for extra commas.")
    match = _RANGE.fullmatch(part)
    if match is None:
        shown = part if len(part) <= 20 else part[:20] + "..."
        raise InvalidPageRangeError(f'"{shown}" is not a page range. Use a form like 1-3,5.')
    start = int(match[1])
    end = int(match[2]) if match[2] else start
    if start < 1:
        raise InvalidPageRangeError("Page numbers start at 1.")
    if end < start:
        raise InvalidPageRangeError(f"The range {start}-{end} is backwards.")
    if end > total:
        raise InvalidPageRangeError(f"Page {end} does not exist. The last page is {total}.")
    return PageRange(start, end)


def group_pages(labels: Sequence[str]) -> tuple[tuple[PageRange, str], ...]:
    """Group neighbouring pages that share a label.

    Requires: ``labels[i]`` is the label of page ``i + 1``.
    Ensures: the ranges are contiguous, do not overlap and cover every page once.
    """
    groups: list[tuple[PageRange, str]] = []
    start = 1
    for label, pages in groupby(labels):
        end = start + sum(1 for _ in pages) - 1
        groups.append((PageRange(start, end), label))
        start = end + 1
    return tuple(groups)


def fill_gaps(labels: Sequence[str | None]) -> tuple[str, ...] | None:
    """Give every page without a label the label of a neighbour.

    A gap takes the label before it. Gaps at the start take the first label after them.

    Ensures: the result is as long as the input, and existing labels are unchanged.
    Returns: ``None`` if there is no label at all.
    """
    current = next((label for label in labels if label is not None), None)
    if current is None:
        return None
    filled: list[str] = []
    for label in labels:
        current = label if label is not None else current
        filled.append(current)
    return tuple(filled)
