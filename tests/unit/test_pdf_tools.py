from pathlib import Path

import pytest

from documind import config
from documind.domain.errors import (
    ConversionError,
    CorruptDocumentError,
    InputTooLongError,
    InputTooShortError,
    InvalidPageRangeError,
    UnsupportedFileError,
)
from documind.services.pdf_tools import PdfTools
from tests.fakes import FakePdfEditor


def make_pdf(folder: Path, name: str, *pages: str) -> Path:
    path = folder / name
    path.write_text("\n".join(["%PDF-fake", *pages]))
    return path


def pages_of(path: Path) -> list[str]:
    return path.read_text().splitlines()[1:]


@pytest.fixture
def tools() -> PdfTools:
    return PdfTools(FakePdfEditor())


def test_merge_keeps_the_given_order(tmp_path: Path, tools: PdfTools) -> None:
    first = make_pdf(tmp_path, "z.pdf", "z1", "z2")
    second = make_pdf(tmp_path, "a.pdf", "a1")
    output = tmp_path / "merged.pdf"
    tools.merge([first, second], output)
    assert pages_of(output) == ["z1", "z2", "a1"]
    assert pages_of(first) == ["z1", "z2"]


def test_merge_needs_two_files(tmp_path: Path, tools: PdfTools) -> None:
    with pytest.raises(InputTooShortError):
        tools.merge([make_pdf(tmp_path, "a.pdf", "a1")], tmp_path / "merged.pdf")


def test_one_bad_file_stops_the_merge(tmp_path: Path, tools: PdfTools) -> None:
    good = make_pdf(tmp_path, "good.pdf", "1")
    fake = tmp_path / "fake.pdf"
    fake.write_text("not a pdf")
    output = tmp_path / "merged.pdf"
    with pytest.raises(UnsupportedFileError):
        tools.merge([good, fake], output)
    with pytest.raises(CorruptDocumentError):
        tools.merge([good, make_pdf(tmp_path, "empty.pdf")], output)
    assert not output.exists()


def test_merge_reports_missing_pages(tmp_path: Path) -> None:
    files = [make_pdf(tmp_path, f"{n}.pdf", "1", "2") for n in range(2)]
    with pytest.raises(ConversionError, match="incomplete"):
        PdfTools(FakePdfEditor(loses_pages=True)).merge(files, tmp_path / "merged.pdf")


def test_split_writes_one_file_per_range(tmp_path: Path, tools: PdfTools) -> None:
    source = make_pdf(tmp_path, "in.pdf", *"abcde")
    outputs = tools.split(source, "4-5, 1, 1-3", tmp_path)
    assert [path.name for path in outputs] == ["pages-4-5.pdf", "pages-1.pdf", "pages-1-3.pdf"]
    assert [pages_of(path) for path in outputs] == [["d", "e"], ["a"], ["a", "b", "c"]]


def test_split_checks_every_range_before_writing(tmp_path: Path, tools: PdfTools) -> None:
    source = make_pdf(tmp_path, "in.pdf", "a", "b")
    with pytest.raises(InvalidPageRangeError, match="last page is 2"):
        tools.split(source, "1,3", tmp_path)
    assert list(tmp_path.iterdir()) == [source]


def test_split_reports_missing_pages(tmp_path: Path) -> None:
    source = make_pdf(tmp_path, "in.pdf", *"abc")
    with pytest.raises(ConversionError, match="incomplete"):
        PdfTools(FakePdfEditor(loses_pages=True)).split(source, "1-3", tmp_path)


def test_page_limit_applies(tmp_path: Path, tools: PdfTools) -> None:
    source = make_pdf(tmp_path, "in.pdf", *["x"] * (config.MAX_PAGES + 1))
    with pytest.raises(InputTooLongError):
        tools.split(source, "1", tmp_path)
