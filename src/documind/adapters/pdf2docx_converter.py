"""Converts PDF to DOCX with pdf2docx."""

import logging
from pathlib import Path

from pdf2docx import Converter

from documind.domain.errors import ConversionError


class Pdf2DocxConverter:
    """Implements ``DocumentConverter`` for PDF to DOCX.

    Heading and list styles are lost. Tables without visible borders can become plain text.
    """

    def convert(self, source: Path, output: Path) -> None:
        # The library reports every page through the root logger, which it also configures.
        root = logging.getLogger()
        previous = root.level
        root.setLevel(logging.WARNING)
        try:
            converter = Converter(str(source))
            try:
                # By default the library skips pages it cannot convert and reports success.
                converter.convert(str(output), ignore_page_error=False, raw_exceptions=True)
            finally:
                converter.close()
        except Exception as error:
            raise ConversionError("The PDF could not be converted to Word.") from error
        finally:
            root.setLevel(previous)
