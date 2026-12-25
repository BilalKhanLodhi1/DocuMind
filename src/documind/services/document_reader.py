"""Reading an uploaded document safely. Shared by the AI use cases."""

from pathlib import Path

from documind.domain.errors import NoExtractableTextError
from documind.domain.models import Document
from documind.ports import TextExtractor
from documind.services.validation import FileType, validate_file, validate_page_count


def read_document(
    extractor: TextExtractor,
    path: Path,
    allowed: tuple[FileType, ...] = (FileType.PDF, FileType.DOCX, FileType.PPTX),
) -> Document:
    """Return the text of a document of an allowed type.

    Ensures: the document is within the limits and has some text.
    Raises: ``ValidationError`` or ``DocumentError``.
    """
    validate_file(path, *allowed)
    document = extractor.extract(path)
    validate_page_count(len(document.pages))
    if not document.text.strip():
        raise NoExtractableTextError(
            "No text was found. Scanned documents are not supported, because they are images."
        )
    return document
