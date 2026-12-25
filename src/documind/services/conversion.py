"""Use cases: Word or PowerPoint to PDF, and PDF to Word."""

from pathlib import Path

from documind.domain.errors import ConversionError, DocumentError, ValidationError
from documind.ports import DocumentConverter, PdfEditor
from documind.services.validation import FileType, validate_file, validate_page_count


class ConversionService:
    """Converts documents. Source files are never changed."""

    def __init__(
        self,
        word_to_pdf: DocumentConverter,
        slides_to_pdf: DocumentConverter,
        pdf_to_word: DocumentConverter,
        editor: PdfEditor,
    ) -> None:
        self._to_pdf = {FileType.DOCX: word_to_pdf, FileType.PPTX: slides_to_pdf}
        self._pdf_to_word = pdf_to_word
        self._editor = editor

    def convert(self, source: Path, folder: Path) -> Path:
        """Convert a DOCX or PPTX to PDF, or a PDF to DOCX, depending on the content.

        Returns: the new file in ``folder``. See ``to_pdf`` and ``to_word``.
        """
        if validate_file(source, *self._to_pdf, FileType.PDF) is FileType.PDF:
            output = folder / "converted.docx"
            self.to_word(source, output)
        else:
            output = folder / "converted.pdf"
            self.to_pdf(source, output)
        return output

    def to_pdf(self, source: Path, output: Path) -> None:
        """Convert a DOCX or PPTX to PDF. Each slide becomes one page.

        Requires: a real DOCX or PPTX within the limits.
        Ensures: ``output`` is a PDF that opens and is within the page limit.
        Raises: ``ValidationError``, ``DocumentError`` or ``ConversionError``.
        """
        file_type = validate_file(source, *self._to_pdf)
        self._to_pdf[file_type].convert(source, output)
        _require_file(output, FileType.PDF)
        try:
            pages = self._editor.page_count(output)
        except DocumentError as error:
            raise ConversionError("The converted PDF cannot be opened.") from error
        # A Word file has no fixed page count, so this is only known now.
        validate_page_count(pages)

    def to_word(self, source: Path, output: Path) -> None:
        """Convert a PDF to DOCX.

        Requires: a valid, unencrypted PDF within the limits.
        Ensures: ``output`` is a DOCX file.
        Raises: ``ValidationError``, ``DocumentError`` or ``ConversionError``.
        """
        validate_file(source, FileType.PDF)
        validate_page_count(self._editor.page_count(source))
        self._pdf_to_word.convert(source, output)
        _require_file(output, FileType.DOCX)


def _require_file(output: Path, expected: FileType) -> None:
    if not output.is_file():
        raise ConversionError("The conversion produced no file.")
    try:
        validate_file(output, expected)
    except (ValidationError, DocumentError) as error:
        raise ConversionError("The converted file is not usable.") from error
