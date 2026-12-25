"""Connects the page to the services and turns results into text.

This module does not import Gradio, so it can be tested without a browser.
"""

import logging
import traceback
from collections.abc import Callable, Sequence
from pathlib import Path

from documind.domain.errors import DocuMindError, EmptyInputError, ValidationError
from documind.domain.models import CharacterLimit, SummaryLength
from documind.services.classification import ClassificationService
from documind.services.conversion import ConversionService
from documind.services.pdf_tools import PdfTools
from documind.services.smart_split import SmartSplitService
from documind.services.summarization import SummarizationService
from documind.ui.work_folder import work_folder

logger = logging.getLogger(__name__)

CHARACTERS = "characters"  # The length choice that uses a number of characters.


class Handlers:
    """One method for each button."""

    def __init__(
        self,
        summaries: SummarizationService,
        types: ClassificationService,
        conversion: ConversionService,
        pdf_tools: PdfTools,
        smart_split: SmartSplitService,
    ) -> None:
        self._summaries = summaries
        self._types = types
        self._conversion = conversion
        self._pdf_tools = pdf_tools
        self._smart_split = smart_split

    def summarize(
        self, text: str, file: str | None, length: str, characters: float | None
    ) -> tuple[str, str]:
        """Return the summary and a line about it. A file is used instead of the text.

        ``characters`` matters only when ``length`` is ``CHARACTERS``.
        """
        choice = _character_limit(characters) if length == CHARACTERS else SummaryLength(length)
        if file:
            result = self._summaries.summarize_file(Path(file), choice)
        else:
            result = self._summaries.summarize(text, choice)
        change = 100 - round(100 * result.summary_words / result.source_words)
        details = (
            f"**{result.source_words:,} words → {result.summary_words:,}** ({change}% shorter)"
        )
        size = f"{len(result.text):,}"
        if isinstance(choice, CharacterLimit):
            size += f" of {choice.characters:,}"
        details += f"\n\n{size} characters, counting spaces"
        if result.unsupported_numbers:
            numbers = ", ".join(result.unsupported_numbers)
            details += f"\n\n⚠️ **Check these numbers.** They are not in the source: {numbers}"
        return result.text, details

    def classify(self, text: str, file: str | None) -> tuple[str, dict[str, float]]:
        """Return a headline and the three best labels. A file is used instead of the text."""
        result = self._types.classify_file(Path(file)) if file else self._types.classify(text)
        if self._types.is_confident(result):
            headline = f"### {result.label.capitalize()}\n{result.confidence:.0%} confident"
        else:
            headline = "### Uncertain\nNo type is a clear match. These are the closest."
        return headline, {label.capitalize(): score for label, score in result.scores[:3]}

    def convert(self, file: str | None) -> str:
        """Return the path of the converted file."""
        source = _required(file)
        with work_folder() as folder:
            return str(self._conversion.convert(source, folder))

    def merge(self, files: Sequence[str] | None) -> str:
        """Return the path of the merged PDF."""
        with work_folder() as folder:
            output = folder / "merged.pdf"
            self._pdf_tools.merge([Path(file) for file in files or ()], output)
            return str(output)

    def split(self, file: str | None, ranges: str) -> list[str]:
        """Return the paths of the new PDFs."""
        source = _required(file)
        with work_folder() as folder:
            return [str(path) for path in self._pdf_tools.split(source, ranges, folder)]

    def suggest(
        self, file: str | None, on_progress: Callable[[int, int], None]
    ) -> tuple[list[list[str]], str]:
        """Return table rows that explain the suggestion, and its ranges as editable text."""
        suggestions = self._smart_split.suggest(_required(file), on_progress)
        rows = [
            [
                str(item.page_range),
                item.label.capitalize(),
                f"{item.confidence:.0%}" if item.confidence else "None",
                ", ".join(map(str, item.unclear_pages)) or "None",
            ]
            for item in suggestions
        ]
        return rows, ",".join(str(item.page_range) for item in suggestions)


def friendly_message(error: Exception) -> str:
    """Return a message that is safe to show, and log anything unexpected."""
    if isinstance(error, DocuMindError):
        return str(error)
    # The error's own text is left out of the log, because it could quote a document.
    frames = "".join(traceback.format_tb(error.__traceback__))
    logger.error("Unexpected %s\n%s", type(error).__name__, frames)
    return "Something went wrong. Please try again, or try a different file."


def _character_limit(characters: float | None) -> CharacterLimit:
    if characters is None or characters < 1 or characters != int(characters):
        raise ValidationError("Enter the number of characters as a whole number, such as 500.")
    return CharacterLimit(int(characters))


def _required(file: str | None) -> Path:
    if not file:
        raise EmptyInputError("Choose a file first.")
    return Path(file)
