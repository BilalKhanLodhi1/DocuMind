"""Immutable values shared by every layer.

Each class checks its invariants when created, so an invalid object cannot exist.
Breaking an invariant is a programming error and raises ``ValueError``. Mistakes in
user input are reported earlier with the typed errors in ``errors.py``.
"""

import math
from dataclasses import dataclass
from enum import Enum


class SummaryLength(Enum):
    """How much detail the user wants in a summary."""

    SHORT = "short"
    MEDIUM = "medium"
    DETAILED = "detailed"


@dataclass(frozen=True, slots=True)
class CharacterLimit:
    """The most characters a summary may have, counting spaces.

    Invariant: at least 1.
    """

    characters: int

    def __post_init__(self) -> None:
        if self.characters < 1:
            raise ValueError("a character limit must be at least 1")


@dataclass(frozen=True, slots=True)
class PageRange:
    """Pages ``start`` to ``end``, counted from 1, both included.

    Invariant: ``1 <= start <= end``.
    """

    start: int
    end: int

    def __post_init__(self) -> None:
        if not 1 <= self.start <= self.end:
            raise ValueError(f"invalid page range: {self.start}-{self.end}")

    def __len__(self) -> int:
        return self.end - self.start + 1

    def __str__(self) -> str:
        return str(self.start) if self.start == self.end else f"{self.start}-{self.end}"


@dataclass(frozen=True, slots=True)
class Document:
    """The text of a document, one string per page.

    Invariant: at least one page. A page may be blank.
    """

    name: str
    pages: tuple[str, ...]

    def __post_init__(self) -> None:
        if not self.pages:
            raise ValueError("a document needs at least one page")

    @property
    def text(self) -> str:
        """All pages joined by blank lines."""
        return "\n\n".join(self.pages)


@dataclass(frozen=True, slots=True)
class Summary:
    """A generated summary and the facts needed to judge it.

    Invariants: the text is not blank and every count is at least 1.
    """

    text: str
    source_words: int
    summary_words: int
    chunks: int
    unsupported_numbers: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.text.strip():
            raise ValueError("a summary cannot be blank")
        if min(self.source_words, self.summary_words, self.chunks) < 1:
            raise ValueError("summary counts must be at least 1")


@dataclass(frozen=True, slots=True)
class Classification:
    """The best label for a text, with the score of every label.

    Invariants: every score is between 0 and 1, scores are sorted from high to low,
    and ``label`` and ``confidence`` are the first entry in ``scores``.
    """

    label: str
    confidence: float
    scores: tuple[tuple[str, float], ...]

    def __post_init__(self) -> None:
        _require_probability(self.confidence)
        for _, score in self.scores:
            _require_probability(score)
        values = [score for _, score in self.scores]
        if values != sorted(values, reverse=True):
            raise ValueError("scores must be sorted from high to low")
        if not self.scores or self.scores[0] != (self.label, self.confidence):
            raise ValueError("the label and confidence must match the top score")


@dataclass(frozen=True, slots=True)
class SplitSuggestion:
    """A run of pages that appear to be one document.

    ``unclear_pages`` had too little text or a low score, and took a neighbour's label.

    Invariants: ``confidence`` is between 0 and 1, and unclear pages are in the range.
    """

    page_range: PageRange
    label: str
    confidence: float
    unclear_pages: tuple[int, ...] = ()

    def __post_init__(self) -> None:
        _require_probability(self.confidence)
        if any(not self.page_range.start <= p <= self.page_range.end for p in self.unclear_pages):
            raise ValueError("unclear pages must be in the range")


def _require_probability(value: float) -> None:
    if math.isnan(value) or not 0 <= value <= 1:
        raise ValueError(f"not a probability: {value}")
