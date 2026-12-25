import io
import zipfile
from pathlib import Path

import pytest

from documind import config
from documind.domain.errors import ConversionError, InputTooLongError, UnsupportedFileError
from documind.services.conversion import ConversionService
from tests.fakes import FakeConverter, FakePdfEditor


def docx_bytes(part: str = "word/document.xml") -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(part, "<xml/>")
    return buffer.getvalue()


PDF = b"%PDF-fake\npage one"
UNUSED = FakeConverter(fails=True)


@pytest.fixture
def word(tmp_path: Path) -> Path:
    path = tmp_path / "in.docx"
    path.write_bytes(docx_bytes())
    return path


@pytest.fixture
def pdf(tmp_path: Path) -> Path:
    path = tmp_path / "in.pdf"
    path.write_bytes(PDF)
    return path


def test_word_to_pdf(word: Path, tmp_path: Path) -> None:
    output = tmp_path / "out.pdf"
    ConversionService(FakeConverter(PDF), UNUSED, UNUSED, FakePdfEditor()).to_pdf(word, output)
    assert output.read_bytes() == PDF
    assert word.read_bytes() == docx_bytes()


def test_pdf_to_word(pdf: Path, tmp_path: Path) -> None:
    output = tmp_path / "out.docx"
    ConversionService(UNUSED, UNUSED, FakeConverter(docx_bytes()), FakePdfEditor()).to_word(
        pdf, output
    )
    assert output.read_bytes() == docx_bytes()
    assert pdf.read_bytes() == PDF


def test_direction_follows_the_content(word: Path, pdf: Path, tmp_path: Path) -> None:
    service = ConversionService(
        FakeConverter(PDF), UNUSED, FakeConverter(docx_bytes()), FakePdfEditor()
    )
    assert service.convert(word, tmp_path) == tmp_path / "converted.pdf"
    assert service.convert(pdf, tmp_path) == tmp_path / "converted.docx"


@pytest.mark.parametrize(
    ("converter", "message"),
    [
        (FakeConverter(fails=True), "failed"),
        (FakeConverter(None), "no file"),
        (FakeConverter(b""), "not usable"),
        (FakeConverter(b"something else"), "not usable"),
        (FakeConverter(b"%PDF-fake"), "cannot be opened"),
    ],
    ids=["converter fails", "missing output", "empty output", "wrong type", "unreadable PDF"],
)
def test_bad_results_are_reported(
    word: Path, tmp_path: Path, converter: FakeConverter, message: str
) -> None:
    service = ConversionService(converter, UNUSED, UNUSED, FakePdfEditor())
    with pytest.raises(ConversionError, match=message):
        service.to_pdf(word, tmp_path / "out.pdf")


def test_wrong_input_type_never_reaches_a_converter(word: Path, pdf: Path, tmp_path: Path) -> None:
    converter = FakeConverter(PDF)
    service = ConversionService(converter, converter, converter, FakePdfEditor())
    with pytest.raises(UnsupportedFileError):
        service.to_pdf(pdf, tmp_path / "out.pdf")
    with pytest.raises(UnsupportedFileError):
        service.to_word(word, tmp_path / "out.docx")
    assert converter.calls == 0


def test_page_limit_applies_both_ways(word: Path, tmp_path: Path) -> None:
    long_pdf = b"%PDF-fake" + b"\nx" * (config.MAX_PAGES + 1)
    source = tmp_path / "long.pdf"
    source.write_bytes(long_pdf)
    service = ConversionService(FakeConverter(long_pdf), UNUSED, UNUSED, FakePdfEditor())
    with pytest.raises(InputTooLongError):
        service.to_word(source, tmp_path / "out.docx")
    with pytest.raises(InputTooLongError):
        service.to_pdf(word, tmp_path / "out.pdf")


def test_slides_use_their_own_converter(tmp_path: Path) -> None:
    source = tmp_path / "in.pptx"
    source.write_bytes(docx_bytes("ppt/presentation.xml"))
    service = ConversionService(UNUSED, FakeConverter(PDF), UNUSED, FakePdfEditor())
    output = service.convert(source, tmp_path)
    assert output == tmp_path / "converted.pdf"
    assert output.read_bytes() == PDF
