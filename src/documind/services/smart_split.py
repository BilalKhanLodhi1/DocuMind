"""Use case: find the separate documents inside a combined PDF."""

from collections.abc import Callable
from pathlib import Path

from documind import config
from documind.domain.errors import InputTooShortError
from documind.domain.models import Classification, Document, PageRange, SplitSuggestion
from documind.domain.page_ranges import fill_gaps, group_pages
from documind.ports import TextExtractor
from documind.services.classification import ClassificationService
from documind.services.document_reader import read_document
from documind.services.validation import FileType

NO_LABEL = "unknown"

OnProgress = Callable[[int, int], None]


class SmartSplitService:
    """Suggests how to split a PDF. It never splits anything itself."""

    def __init__(self, types: ClassificationService, extractor: TextExtractor) -> None:
        self._types = types
        self._extractor = extractor

    def suggest(self, path: Path, on_progress: OnProgress) -> tuple[SplitSuggestion, ...]:
        """Suggest ranges for a PDF. See ``suggest_for``."""
        document = read_document(self._extractor, path, allowed=(FileType.PDF,))
        return self.suggest_for(document, on_progress)

    def suggest_for(
        self, document: Document, on_progress: OnProgress = lambda done, total: None
    ) -> tuple[SplitSuggestion, ...]:
        """Classify each page and group neighbouring pages of the same type.

        A page that is nearly blank or unclear takes the label of the page before it. If
        no page is clear, the result is one range labelled ``unknown``.

        Requires: at least 2 pages.
        Ensures: the ranges are contiguous, do not overlap and cover every page once.
        Raises: ``InputTooShortError`` or ``ModelError``.

        Known limit: two documents of the same type in a row look like one.
        """
        total = len(document.pages)
        if total < 2:
            raise InputTooShortError("The PDF has only one page, so there is nothing to split.")

        results: list[Classification | None] = []
        for number, page in enumerate(document.pages, start=1):
            results.append(self._classify(page))
            on_progress(number, total)

        labels = fill_gaps([result.label if result else None for result in results])
        if labels is None:
            every_page = tuple(range(1, total + 1))
            return (SplitSuggestion(PageRange(1, total), NO_LABEL, 0.0, every_page),)
        return tuple(_suggestion(pages, label, results) for pages, label in group_pages(labels))

    def _classify(self, page: str) -> Classification | None:
        """Return the type of a page, or ``None`` if it is not clear."""
        if len(page.split()) < config.MIN_PAGE_WORDS:
            return None
        result = self._types.classify(page)
        return result if self._types.is_confident(result) else None


def _suggestion(
    pages: PageRange, label: str, results: list[Classification | None]
) -> SplitSuggestion:
    """Describe one range. Its confidence is the average of its clear pages."""
    clear: list[float] = []
    unclear: list[int] = []
    for number in range(pages.start, pages.end + 1):
        result = results[number - 1]
        if result is None:
            unclear.append(number)
        else:
            clear.append(result.confidence)
    return SplitSuggestion(pages, label, sum(clear) / len(clear), tuple(unclear))
