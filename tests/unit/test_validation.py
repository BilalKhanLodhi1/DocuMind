import zipfile
from pathlib import Path

import pytest

from documind import config
from documind.domain.errors import (
    CorruptDocumentError,
    DocuMindError,
    EmptyInputError,
    InputTooLongError,
    InputTooShortError,
    UnsupportedFileError,
    UnsupportedLanguageError,
)
from documind.services.validation import (
    FileType,
    validate_file,
    validate_language,
    validate_merge_count,
    validate_page_count,
    validate_text,
)
from tests.fakes import FakeLanguageDetector


def make_file(folder: Path, content: bytes, name: str = "upload") -> Path:
    path = folder / name
    path.write_bytes(content)
    return path


def make_zip(folder: Path, *names: str) -> Path:
    path = folder / "upload.docx"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in names:
            archive.writestr(name, "<xml/>")
    return path


@pytest.mark.parametrize("text", ["", " \n\t "])
def test_blank_text_is_rejected(text: str) -> None:
    with pytest.raises(EmptyInputError):
        validate_text(text)


def test_minimum_words_boundary() -> None:
    validate_text("word " * 50, min_words=50)
    with pytest.raises(InputTooShortError, match="49 words"):
        validate_text("word " * 49, min_words=50)


def test_maximum_characters_boundary() -> None:
    validate_text("x" * config.MAX_TEXT_CHARACTERS)
    with pytest.raises(InputTooLongError, match="50,001"):
        validate_text("x" * (config.MAX_TEXT_CHARACTERS + 1))


def test_only_english_is_accepted() -> None:
    validate_language("Hello there", FakeLanguageDetector("en"))
    for language in ("fr", "unknown"):
        with pytest.raises(UnsupportedLanguageError):
            validate_language("Bonjour", FakeLanguageDetector(language))


def test_page_count_boundary() -> None:
    validate_page_count(config.MAX_PAGES)
    with pytest.raises(InputTooLongError, match="101 pages"):
        validate_page_count(config.MAX_PAGES + 1)


@pytest.mark.parametrize(
    ("count", "error"),
    [(0, EmptyInputError), (1, InputTooShortError), (11, InputTooLongError)],
)
def test_merge_count_outside_limits(count: int, error: type[DocuMindError]) -> None:
    with pytest.raises(error):
        validate_merge_count([Path("a.pdf")] * count)


@pytest.mark.parametrize("count", [2, 10])
def test_merge_count_within_limits(count: int) -> None:
    validate_merge_count([Path("a.pdf")] * count)


def test_recognises_real_types_whatever_the_name(tmp_path: Path) -> None:
    pdf = make_file(tmp_path, b"%PDF-1.7\n...", name="misnamed.docx")
    assert validate_file(pdf, FileType.PDF, FileType.DOCX) is FileType.PDF
    docx = make_zip(tmp_path, "[Content_Types].xml", "word/document.xml")
    assert validate_file(docx, FileType.DOCX) is FileType.DOCX


@pytest.mark.parametrize("content", [b"MZ\x90\x00 program", b"plain text", b"%PD"])
def test_fake_extension_is_rejected(tmp_path: Path, content: bytes) -> None:
    path = make_file(tmp_path, content, name="fake.pdf")
    with pytest.raises(UnsupportedFileError, match="not a valid PDF file"):
        validate_file(path, FileType.PDF)


def test_real_type_must_be_allowed(tmp_path: Path) -> None:
    pdf = make_file(tmp_path, b"%PDF-1.7")
    with pytest.raises(UnsupportedFileError, match="not a valid DOCX file"):
        validate_file(pdf, FileType.DOCX)


def test_other_zip_files_are_not_word_documents(tmp_path: Path) -> None:
    with pytest.raises(UnsupportedFileError, match="not a valid DOCX"):
        validate_file(make_zip(tmp_path, "xl/workbook.xml"), FileType.DOCX)


def test_macros_are_rejected(tmp_path: Path) -> None:
    path = make_zip(tmp_path, "word/document.xml", "word/vbaProject.bin")
    with pytest.raises(UnsupportedFileError, match="macros"):
        validate_file(path, FileType.DOCX)


def test_zip_bomb_is_rejected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "bomb.docx"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("word/document.xml", "0" * 100_000)
    assert path.stat().st_size < 1_000
    validate_file(path, FileType.DOCX)
    monkeypatch.setattr(config, "MAX_UNCOMPRESSED_OFFICE_BYTES", 99_999)
    with pytest.raises(InputTooLongError, match="unpacked"):
        validate_file(path, FileType.DOCX)


def test_damaged_zip_is_reported_as_corrupt(tmp_path: Path) -> None:
    with pytest.raises(CorruptDocumentError):
        validate_file(make_file(tmp_path, b"PK\x03\x04 cut off"), FileType.DOCX)


def test_old_or_encrypted_word_file_has_a_helpful_message(tmp_path: Path) -> None:
    path = make_file(tmp_path, b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1 rest")
    with pytest.raises(UnsupportedFileError, match="without a password"):
        validate_file(path, FileType.DOCX)


def test_file_size_limits(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(EmptyInputError):
        validate_file(make_file(tmp_path, b""), FileType.PDF)
    monkeypatch.setattr(config, "MAX_FILE_BYTES", 8)
    validate_file(make_file(tmp_path, b"%PDF-1.7"), FileType.PDF)
    with pytest.raises(InputTooLongError, match="too large"):
        validate_file(make_file(tmp_path, b"%PDF-1.7\n"), FileType.PDF)


def test_caller_must_name_an_allowed_type(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="at least one"):
        validate_file(make_file(tmp_path, b"%PDF-1.7"))


def test_recognises_powerpoint(tmp_path: Path) -> None:
    path = make_zip(tmp_path, "[Content_Types].xml", "ppt/presentation.xml")
    assert validate_file(path, FileType.PDF, FileType.PPTX) is FileType.PPTX
    with pytest.raises(UnsupportedFileError, match="not a valid DOCX"):
        validate_file(path, FileType.DOCX)


def test_powerpoint_macros_are_rejected(tmp_path: Path) -> None:
    path = make_zip(tmp_path, "ppt/presentation.xml", "ppt/vbaProject.bin")
    with pytest.raises(UnsupportedFileError, match="macros"):
        validate_file(path, FileType.PPTX)


def test_a_file_that_claims_two_types_is_rejected(tmp_path: Path) -> None:
    path = make_zip(tmp_path, "word/document.xml", "ppt/presentation.xml")
    with pytest.raises(UnsupportedFileError, match="not a valid"):
        validate_file(path, FileType.DOCX, FileType.PPTX)
