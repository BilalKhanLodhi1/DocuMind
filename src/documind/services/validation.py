"""Checks on user input, made before any model or document library sees it."""

import zipfile
from collections.abc import Sequence
from enum import Enum
from pathlib import Path

from documind import config
from documind.domain.errors import (
    CorruptDocumentError,
    EmptyInputError,
    InputTooLongError,
    InputTooShortError,
    UnsupportedFileError,
    UnsupportedLanguageError,
)
from documind.ports import LanguageDetector

_PDF_HEADER = b"%PDF-"
_ZIP_HEADER = b"PK\x03\x04"
# Used by old .doc and .ppt files, and by newer ones saved with a password.
_OLE_HEADER = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"


class FileType(Enum):
    """Document types DocuMind accepts."""

    PDF = "PDF"
    DOCX = "DOCX"
    PPTX = "PPTX"


# The part that every file of the type must contain.
_OFFICE_PARTS = {
    "word/document.xml": FileType.DOCX,
    "ppt/presentation.xml": FileType.PPTX,
}


def validate_text(text: str, min_words: int = 1) -> None:
    """Check that text is present and within the size limits.

    Raises: ``EmptyInputError``, ``InputTooShortError`` or ``InputTooLongError``.
    """
    if not text.strip():
        raise EmptyInputError("Enter some text first.")
    if len(text) > config.MAX_TEXT_CHARACTERS:
        raise InputTooLongError(
            f"The text has {len(text):,} characters. The limit is {config.MAX_TEXT_CHARACTERS:,}."
        )
    words = len(text.split())
    if words < min_words:
        raise InputTooShortError(f"The text has {words} words. At least {min_words} are needed.")


def validate_language(text: str, detector: LanguageDetector) -> None:
    """Check that text is in English.

    Raises: ``UnsupportedLanguageError``.
    """
    if detector.detect(text) != config.SUPPORTED_LANGUAGE:
        raise UnsupportedLanguageError("Only English text is supported.")


def validate_page_count(pages: int) -> None:
    """Check that a document is not too long.

    Raises: ``InputTooLongError``.
    """
    if pages > config.MAX_PAGES:
        raise InputTooLongError(f"The document has {pages} pages. The limit is {config.MAX_PAGES}.")


def validate_merge_count(paths: Sequence[Path]) -> None:
    """Check that the number of files to merge is allowed.

    Raises: ``EmptyInputError``, ``InputTooShortError`` or ``InputTooLongError``.
    """
    if not paths:
        raise EmptyInputError("Choose the PDF files to merge.")
    if len(paths) < config.MIN_MERGE_FILES:
        raise InputTooShortError(f"Choose at least {config.MIN_MERGE_FILES} files to merge.")
    if len(paths) > config.MAX_MERGE_FILES:
        raise InputTooLongError(f"Choose at most {config.MAX_MERGE_FILES} files to merge.")


def validate_file(path: Path, *allowed: FileType) -> FileType:
    """Check a file's size and real content, and return its type.

    The file extension is ignored, because anyone can rename a file.

    Requires: ``path`` is an existing file and at least one type is allowed.
    Ensures: the content starts like the returned type, which is one of ``allowed``.
        A DOCX or PPTX has no macros and is not a ZIP bomb. The file is not changed.
    Raises: ``EmptyInputError``, ``InputTooLongError``, ``UnsupportedFileError`` or
        ``CorruptDocumentError``.
    """
    if not allowed:
        raise ValueError("at least one file type must be allowed")
    size = path.stat().st_size
    if size == 0:
        raise EmptyInputError("The file is empty.")
    if size > config.MAX_FILE_BYTES:
        limit = config.MAX_FILE_BYTES // (1024 * 1024)
        raise InputTooLongError(f"The file is too large. The limit is {limit} MB.")

    file_type = _detect_type(path)
    if file_type not in allowed:
        expected = " or ".join(kind.value for kind in allowed)
        raise UnsupportedFileError(f"This is not a valid {expected} file.")
    return file_type


def _detect_type(path: Path) -> FileType | None:
    with path.open("rb") as file:
        header = file.read(8)
    if header.startswith(_PDF_HEADER):
        return FileType.PDF
    if header == _OLE_HEADER:
        raise UnsupportedFileError(
            "Old .doc and .ppt files and password-protected files are not supported. "
            "Save the file as a .docx or .pptx without a password."
        )
    return _detect_office_type(path) if header.startswith(_ZIP_HEADER) else None


def _detect_office_type(path: Path) -> FileType | None:
    """Return the type of a Word or PowerPoint file. Refuse macros and ZIP bombs."""
    try:
        with zipfile.ZipFile(path) as archive:
            entries = archive.infolist()
    except (zipfile.BadZipFile, NotImplementedError, UnicodeDecodeError) as error:
        raise CorruptDocumentError("The file is damaged and cannot be opened.") from error

    names = {entry.filename.lower() for entry in entries}
    found = [kind for part, kind in _OFFICE_PARTS.items() if part in names]
    if len(found) != 1:
        return None
    if any(name.endswith("vbaproject.bin") for name in names):
        raise UnsupportedFileError("Files with macros are not accepted.")
    if sum(entry.file_size for entry in entries) > config.MAX_UNCOMPRESSED_OFFICE_BYTES:
        raise InputTooLongError("The file is too large once it is unpacked.")
    return found[0]
