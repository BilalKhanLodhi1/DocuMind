"""Reads real files and detects real languages. Needs no models."""

import zipfile
from pathlib import Path

import pytest

docx = pytest.importorskip("docx")
pptx = pytest.importorskip("pptx")
pymupdf = pytest.importorskip("pymupdf")
pytest.importorskip("langdetect")

from documind.adapters.language_detector import LangdetectDetector  # noqa: E402
from documind.adapters.text_extractor import FileTextExtractor  # noqa: E402
from documind.domain.errors import CorruptDocumentError, NoExtractableTextError  # noqa: E402
from documind.services.document_reader import read_document  # noqa: E402

pytestmark = pytest.mark.integration


def test_reads_each_pdf_page_and_keeps_blank_ones(tmp_path: Path) -> None:
    path = tmp_path / "in.pdf"
    with pymupdf.open() as document:
        document.new_page().insert_text((72, 72), "First page.")
        document.new_page()
        document.new_page().insert_text((72, 72), "Third page.")
        document.save(path)
    pages = read_document(FileTextExtractor(), path).pages
    assert [page.strip() for page in pages] == ["First page.", "", "Third page."]


def test_a_pdf_without_text_is_explained(tmp_path: Path) -> None:
    path = tmp_path / "scan.pdf"
    with pymupdf.open() as document:
        document.new_page().draw_rect((10, 10, 200, 200))
        document.save(path)
    with pytest.raises(NoExtractableTextError):
        read_document(FileTextExtractor(), path)


def test_reads_word_text_and_tables_in_order(tmp_path: Path) -> None:
    path = tmp_path / "in.docx"
    document = docx.Document()
    document.add_paragraph("Before.")
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text, table.cell(0, 1).text = "Chairs", "850"
    document.add_paragraph("After.")
    document.save(path)
    result = read_document(FileTextExtractor(), path)
    assert result.pages == ("Before.\n\nChairs\t850\n\nAfter.",)


def test_damaged_word_file_is_reported(tmp_path: Path) -> None:
    path = tmp_path / "bad.docx"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("word/document.xml", "<broken")
    with pytest.raises(CorruptDocumentError):
        read_document(FileTextExtractor(), path)


@pytest.mark.parametrize(
    ("text", "language"),
    [
        ("The library reopened on Monday after a long renovation of the building.", "en"),
        ("La bibliothèque a rouvert lundi après une longue rénovation du bâtiment.", "fr"),
        ("Die Bibliothek wurde am Montag nach einer langen Renovierung eröffnet.", "de"),
        ("یہ کتب خانہ پیر کو دوبارہ کھل گیا اور لوگ بہت خوش ہیں", "ur"),
        ("12345 67890", "unknown"),
    ],
)
def test_detects_the_language(text: str, language: str) -> None:
    assert LangdetectDetector().detect(text) == language


def make_slides(path: Path) -> Path:
    presentation = pptx.Presentation()
    first = presentation.slides.add_slide(presentation.slide_layouts[1])
    first.shapes.title.text = "River report"
    first.placeholders[1].text = "Water is cleaner\nFish returned."
    first.notes_slide.notes_text_frame.text = "Thank the volunteers"
    presentation.slides.add_slide(presentation.slide_layouts[6])
    third = presentation.slides.add_slide(presentation.slide_layouts[6])
    size = pptx.util.Inches(2)
    table = third.shapes.add_table(1, 2, 0, 0, size, size).table
    table.cell(0, 0).text, table.cell(0, 1).text = "Sites", "18"
    group = third.shapes.add_group_shape()
    group.shapes.add_textbox(0, 0, size, size).text_frame.text = "Inside a group"
    presentation.save(path)
    return path


def test_reads_each_slide_with_notes_tables_and_groups(tmp_path: Path) -> None:
    result = read_document(FileTextExtractor(), make_slides(tmp_path / "in.pptx"))
    assert result.pages == (
        "River report.\n\nWater is cleaner.\n\nFish returned.\n\nThank the volunteers.",
        "",
        "Sites\t18.\n\nInside a group.",
    )


def test_slides_without_text_are_explained(tmp_path: Path) -> None:
    path = tmp_path / "empty.pptx"
    pptx.Presentation().save(path)
    with pytest.raises(NoExtractableTextError):
        read_document(FileTextExtractor(), path)


def test_damaged_powerpoint_file_is_reported(tmp_path: Path) -> None:
    path = tmp_path / "bad.pptx"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("ppt/presentation.xml", "<broken")
    with pytest.raises(CorruptDocumentError, match="PowerPoint"):
        read_document(FileTextExtractor(), path)
