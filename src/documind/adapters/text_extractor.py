"""Reads the text of PDF and DOCX files."""

from pathlib import Path

import docx
from docx.table import Table

from documind.adapters.pypdf_editor import open_pdf, translated_pdf_errors
from documind.domain.errors import CorruptDocumentError
from documind.domain.models import Document


class FileTextExtractor:
    """Implements ``TextExtractor``.

    A Word file does not store its page breaks, so it is returned as one page.
    """

    def extract(self, path: Path) -> Document:
        with path.open("rb") as file:
            is_pdf = file.read(5) == b"%PDF-"
        pages = _pdf_pages(path) if is_pdf else (_docx_text(path),)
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
