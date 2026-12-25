"""Reads the text of PDF, DOCX and PPTX files."""

import zipfile
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

import docx
import pptx
from docx.table import Table
from pptx.enum.shapes import MSO_SHAPE_TYPE

from documind.adapters.pypdf_editor import open_pdf, translated_pdf_errors
from documind.domain.errors import CorruptDocumentError
from documind.domain.models import Document


class FileTextExtractor:
    """Implements ``TextExtractor``.

    A Word file does not store its page breaks, so it is returned as one page. A
    presentation has one page for each slide, with the speaker notes after its text.
    """

    def extract(self, path: Path) -> Document:
        with path.open("rb") as file:
            is_pdf = file.read(5) == b"%PDF-"
        if is_pdf:
            pages = _pdf_pages(path)
        elif _is_presentation(path):
            pages = _slides(path)
        else:
            pages = (_docx_text(path),)
        return Document(path.name, pages)


def _pdf_pages(path: Path) -> tuple[str, ...]:
    with translated_pdf_errors(), open_pdf(path) as reader:
        return tuple(page.extract_text() for page in reader.pages)


def _docx_text(path: Path) -> str:
    try:
        blocks = []
        for block in docx.Document(str(path)).iter_inner_content():
            if isinstance(block, Table):
                blocks += ["\t".join(cell.text for cell in row.cells) for row in block.rows]
            else:
                blocks.append(block.text)
    except OSError:
        raise
    except Exception as error:  # Damaged XML makes python-docx raise many types.
        raise CorruptDocumentError("The Word file is damaged and cannot be read.") from error
    # Blank lines keep headings and table rows from running into the next sentence.
    return "\n\n".join(blocks)


def _is_presentation(path: Path) -> bool:
    try:
        with zipfile.ZipFile(path) as archive:
            return "ppt/presentation.xml" in {name.lower() for name in archive.namelist()}
    except zipfile.BadZipFile as error:
        raise CorruptDocumentError("The file is damaged and cannot be read.") from error


def _slides(path: Path) -> tuple[str, ...]:
    try:
        pages = []
        for slide in pptx.Presentation(str(path)).slides:
            lines = list(_shape_lines(slide.shapes))
            if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
                lines += slide.notes_slide.notes_text_frame.text.splitlines()
            pages.append("\n\n".join(_as_sentence(line) for line in lines if line.strip()))
    except OSError:
        raise
    except Exception as error:  # Damaged XML makes python-pptx raise many types.
        raise CorruptDocumentError("The PowerPoint file is damaged and cannot be read.") from error
    # A presentation without slides still needs one page, which is then reported as blank.
    return tuple(pages) or ("",)


def _shape_lines(shapes: Iterable[Any]) -> Iterator[str]:
    for shape in shapes:
        if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
            yield from _shape_lines(shape.shapes)
        elif shape.has_text_frame:
            yield from (paragraph.text for paragraph in shape.text_frame.paragraphs)
        elif shape.has_table:
            yield from ("\t".join(cell.text for cell in row.cells) for row in shape.table.rows)


def _as_sentence(line: str) -> str:
    """End a line with a full stop, because bullet points rarely have one.

    Without it, the summary model reads neighbouring points as one long sentence.
    """
    line = line.strip()
    return line if line.endswith((".", "!", "?", ":", ";")) else f"{line}."
