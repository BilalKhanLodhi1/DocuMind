"""Use cases: merge and split PDFs."""

from collections.abc import Sequence
from pathlib import Path

from documind.domain.errors import ConversionError
from documind.domain.page_ranges import parse_ranges
from documind.ports import PdfEditor
from documind.services.validation import (
    FileType,
    validate_file,
    validate_merge_count,
    validate_page_count,
)


class PdfTools:
    """Merges and splits PDFs. Source files are never changed."""

    def __init__(self, editor: PdfEditor) -> None:
        self._editor = editor

    def merge(self, paths: Sequence[Path], output: Path) -> None:
        """Join PDFs into one file, in the given order.

        Requires: 2 to 10 valid, unencrypted PDFs within the limits; ``output`` is not
            one of them.
        Ensures: ``output`` has as many pages as all the inputs together.
        Raises: ``ValidationError``, ``DocumentError`` or ``ConversionError``.
        """
        validate_merge_count(paths)
        expected = sum(self._checked_page_count(path) for path in paths)
        self._editor.merge(paths, output)
        self._require_pages(output, expected)

    def split(self, path: Path, ranges: str, folder: Path) -> tuple[Path, ...]:
        """Write one PDF for each range in text such as ``"1-3,5"``.

        Requires: a valid, unencrypted PDF within the limits; ``folder`` exists.
        Ensures: one file per range, in the order typed, each with the expected number
            of pages. File names are generated and never come from the user.
        Raises: ``ValidationError``, ``DocumentError`` or ``ConversionError``.
        """
        total = self._checked_page_count(path)
        outputs: list[Path] = []
        for page_range in parse_ranges(ranges, total):
            output = folder / f"pages-{page_range}.pdf"
            self._editor.extract_pages(path, page_range, output)
            self._require_pages(output, len(page_range))
            outputs.append(output)
        return tuple(outputs)

    def _checked_page_count(self, path: Path) -> int:
        validate_file(path, FileType.PDF)
        pages = self._editor.page_count(path)
        validate_page_count(pages)
        return pages

    def _require_pages(self, output: Path, expected: int) -> None:
        if self._editor.page_count(output) != expected:
            raise ConversionError("The new PDF is incomplete, so it was not kept.")
