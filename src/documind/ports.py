"""Interfaces the services need. Adapters implement them with real tools.

Implementations must translate their library's exceptions into the errors in
``documind.domain.errors``, so no library detail reaches a service.
"""

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Protocol

from documind.domain.models import Document, PageRange


class SummarizerModel(Protocol):
    """Writes summaries. Raises ``ModelError`` on failure."""

    def count_tokens(self, text: str) -> int:
        """Return how many model tokens the text uses."""
        ...

    def summarize(self, text: str, min_tokens: int, max_tokens: int) -> str:
        """Return a summary of about ``min_tokens`` to ``max_tokens`` tokens."""
        ...


class ClassifierModel(Protocol):
    """Scores labels for a text. Raises ``ModelError`` on failure."""

    def classify(self, text: str, labels: Sequence[str]) -> Mapping[str, float]:
        """Return a score from 0 to 1 for every label."""
        ...


class LanguageDetector(Protocol):
    """Recognises the language of a text."""

    def detect(self, text: str) -> str:
        """Return an ISO 639-1 code such as ``en``, or ``unknown``."""
        ...


class TextExtractor(Protocol):
    """Reads the text of a document. Raises ``DocumentError`` on failure."""

    def extract(self, path: Path) -> Document:
        """Return the document's text, page by page."""
        ...


class PdfEditor(Protocol):
    """Reads and rearranges PDF pages. Raises ``DocumentError`` on failure."""

    def page_count(self, path: Path) -> int:
        """Return the number of pages."""
        ...

    def merge(self, paths: Sequence[Path], output: Path) -> None:
        """Write all pages of every file to ``output``, in order."""
        ...

    def extract_pages(self, path: Path, pages: PageRange, output: Path) -> None:
        """Write the chosen pages to ``output``."""
        ...


class DocumentConverter(Protocol):
    """Converts one document format to another. Raises ``ConversionError`` on failure."""

    def convert(self, source: Path, output: Path) -> None:
        """Write the converted document to ``output`` and leave ``source`` unchanged."""
        ...
