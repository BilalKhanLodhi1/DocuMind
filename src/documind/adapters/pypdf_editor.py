"""Counts, merges and extracts PDF pages with pypdf."""

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from pypdf.errors import DependencyError

from documind.domain.errors import CorruptDocumentError, DocuMindError, EncryptedDocumentError
from documind.domain.models import PageRange

_ENCRYPTED = "The PDF is password-protected or restricted. Remove the protection first."


class PypdfEditor:
    """Implements ``PdfEditor``."""

    def page_count(self, path: Path) -> int:
        with _translated_errors(), _open(path) as reader:
            return len(reader.pages)

    def merge(self, paths: Sequence[Path], output: Path) -> None:
        with _translated_errors(), PdfWriter() as writer:
            for path in paths:
                with _open(path) as reader:
                    writer.append(reader)
            writer.write(output)

    def extract_pages(self, path: Path, pages: PageRange, output: Path) -> None:
        with _translated_errors(), _open(path) as reader, PdfWriter() as writer:
            writer.append(reader, pages=(pages.start - 1, pages.end))
            writer.write(output)


@contextmanager
def _open(path: Path) -> Iterator[PdfReader]:
    try:
        reader = PdfReader(path)
    except DependencyError as error:
        # pypdf needs an extra library even to open a PDF with AES encryption.
        raise EncryptedDocumentError(_ENCRYPTED) from error
    with reader:
        if reader.is_encrypted:
            raise EncryptedDocumentError(_ENCRYPTED)
        if len(reader.pages) == 0:
            raise CorruptDocumentError("The PDF has no pages.")
        yield reader


@contextmanager
def _translated_errors() -> Iterator[None]:
    try:
        yield
    except (DocuMindError, OSError):
        raise
    except Exception as error:
        # Damaged files make pypdf raise many types, including KeyError and RecursionError.
        raise CorruptDocumentError("The PDF is damaged and cannot be read.") from error
